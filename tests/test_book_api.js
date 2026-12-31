'use strict';

const {test} = require('node:test');
const assert = require('node:assert/strict');
const http = require('node:http');
const {once} = require('node:events');
const solve = require('../book_api');

async function fixture(t, reply) {
  const traffic = [];
  const server = http.createServer(async (req, res) => {
    const chunks = [];
    for await (const chunk of req) chunks.push(chunk);
    const call = {url: req.url, auth: req.headers.authorization, body: JSON.parse(Buffer.concat(chunks))};
    traffic.push(call);
    reply(res, call, traffic.length);
  });
  server.listen(0, '127.0.0.1');
  await once(server, 'listening');
  t.after(() => server.close());
  return {traffic, baseUrl: `http://127.0.0.1:${server.address().port}/v1`};
}

function send(res, answers) {
  res.writeHead(200, {'Content-Type': 'application/json'});
  res.end(JSON.stringify({choices: [{message: {content: JSON.stringify(answers)}}]}));
}

test('bundled local visual model constrains mathematical answers to requested keys', async t => {
  const answer = String.raw`\frac{1}{2}`;
  const mock = await fixture(t, res => send(res, {19: answer}));
  const request = {
    baseUrl: mock.baseUrl, model: 'qwen35-9b',
    questions: [{id: 19, kind: 'fill', text: '求值', image: 'data:image/jpeg;base64,/9j/4A=='}]
  };
  assert.deepEqual(await solve(request), {answers: {19: answer}, errors: []});
  const format = mock.traffic[0].body.response_format;
  assert.equal(format.type, 'json_schema');
  assert.deepEqual(format.json_schema.schema, {
    type: 'object', properties: {19: {type: 'string'}}, required: ['19'], additionalProperties: false
  });
  await solve({...request, model: 'other-model'});
  assert.equal(mock.traffic[1].body.response_format, undefined);
  await solve({...request, questions: [{id: 19, kind: 'fill', text: '求值'}]});
  assert.equal(mock.traffic[2].body.response_format, undefined);
});

test('local API batches by question and sends only question material plus requested crops', async t => {
  const mock = await fixture(t, (res, call, i) => {
    if (i === 1) send(res, {1: ' a ', 2: 'Ｅ、C', 3: '3；；1.5', 4: 'x^2\n结论'});
    else send(res, {5: 'D'});
  });
  const result = await solve({
    baseUrl: mock.baseUrl, model: 'fake', apiKey: 'test-local-key',
    questions: [
      {printed: 1, text: '题一', type: 'choice', image: 'data:image/jpeg;base64,/9j/4A==', answer: 'internal-answer', privateInk: 'private-ink'},
      {printed: 2, text: '题二', kind: 'multi', alphabet: 'ABCDE', passage: '共用材料'},
      {printed: 3, text: '题三', type: 'fill'},
      {printed: 4, text: '题四', type: 'work', slots: ['private-slots']},
      {printed: 5, text: '题五', kind: 'single'},
      {printed: 6, text: 'hold-this-question', hold: '待核验'}
    ]
  });
  assert.deepEqual(result, {answers: {1: 'A', 2: 'CE', 3: '3;;1.5', 4: 'x^2\n结论', 5: 'D'}, errors: []});
  assert.equal(mock.traffic.length, 2);
  const [withImage, onlyText] = mock.traffic;
  assert.equal(withImage.url, '/v1/chat/completions');
  assert.equal(withImage.auth, 'Bearer test-local-key');
  assert.equal(withImage.body.model, 'fake');
  assert.equal(withImage.body.messages[1].content[1].type, 'image_url');
  assert.match(JSON.stringify(withImage.body), /共用材料/);
  assert.equal(typeof onlyText.body.messages[1].content, 'string');
  assert.doesNotMatch(JSON.stringify(mock.traffic.map(call => call.body)), /internal-answer|private-ink|private-slots|hold-this-question|test-local-key/);
});

test('endpoint refuses redirects and never includes redirect information in errors', async t => {
  const mock = await fixture(t, res => {
    res.writeHead(307, {Location: '/secret-redirect'});
    res.end('secret-redirect');
  });
  const result = await solve({baseUrl: mock.baseUrl, model: 'fake', apiKey: 'secret-key', questions: [{id: 1, text: '问题'}]});
  assert.equal(mock.traffic.length, 1);
  assert.deepEqual(result.answers, {});
  assert.deepEqual(result.errors[0].questions, ['1']);
  assert.doesNotMatch(JSON.stringify(result), /secret-key|secret-redirect/);
  await assert.rejects(solve({baseUrl: 'http://example.invalid/v1', model: 'fake', questions: []}), /HTTPS/);
  await assert.rejects(solve({baseUrl: 'https://example.invalid/v1?api_key=secret', model: 'fake', questions: []}), /密钥/);
});

test('invalid answers stay unresolved while a later batch still returns answers', async t => {
  const mock = await fixture(t, (res, call, i) => {
    if (i === 1) send(res, {1: 'A', 2: 'AB', 3: 'EE', 4: '', 1000: 'D'});
    else send(res, {5: 'C'});
  });
  const result = await solve({
    baseUrl: mock.baseUrl + '/chat/completions', model: 'fake',
    questions: Array.from({length: 5}, (_, i) => ({id: i + 1, kind: i === 2 ? 'multi' : 'single', alphabet: 'ABCDE', text: '题目'}))
  });
  assert.deepEqual(result.answers, {1: 'A', 4: '', 5: 'C'});
  assert.deepEqual(result.errors[0].questions, ['2', '3']);
});

test('an API that stalls during its response is bounded by the request deadline', async t => {
  const timeout = AbortSignal.timeout.bind(AbortSignal);
  t.mock.method(AbortSignal, 'timeout', () => timeout(160));
  const mock = await fixture(t, res => {
    res.writeHead(200, {'Content-Type': 'application/json'});
    res.write('{"choices":');
  });
  const result = await solve({baseUrl: mock.baseUrl, model: 'fake', questions: [{id: 1, text: '问题'}]});
  assert.equal(mock.traffic.length, 1);
  assert.deepEqual(result, {answers: {}, errors: [{questions: ['1'], message: 'API 请求超时'}]});
});

test('local visual requests use a single deadline while waiting for headers', async t => {
  const timeout = AbortSignal.timeout.bind(AbortSignal);
  let deadline;
  t.mock.method(AbortSignal, 'timeout', ms => {deadline = ms; return timeout(140)});
  const mock = await fixture(t, () => {});
  const result = await solve({baseUrl: mock.baseUrl, model: 'local', questions: [{id: 2, text: '图像'}]});
  assert.equal(deadline, 600000);
  assert.equal(mock.traffic.length, 1);
  assert.equal(result.errors[0].message, 'API 请求超时');
});

test('loopback transport limits bytes before JSON decoding', async t => {
  const mock = await fixture(t, res => res.end('x'.repeat(530000)));
  const result = await solve({baseUrl: mock.baseUrl, model: 'local', questions: [{id: 2, text: '测试'}]});
  assert.deepEqual(result.answers, {});
  assert.equal(result.errors.length, 1);
  assert.doesNotMatch(JSON.stringify(result), /xxxx/);
});
