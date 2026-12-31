'use strict';

const {isIP} = require('node:net');

const REQUEST_TIMEOUT_MS = 120_000;
const MAX_REPLY_BYTES = 512_000;
const MAX_QUESTIONS = 180;
const MAX_JPEG_LENGTH = 1_400_000;
const MAX_BATCH_LENGTH = 2_800_000;

function endpoint(baseUrl) {
  if (typeof baseUrl !== 'string' || baseUrl.length > 2048) throw Error('请输入有效的 API 地址');
  let url;
  try {
    url = new URL(baseUrl.trim());
  } catch {
    throw Error('请输入有效的 API 地址');
  }
  const host = url.hostname;
  const loopback = host === 'localhost' || host === '[::1]' || (isIP(host) === 4 && host.startsWith('127.'));
  if ((url.protocol !== 'https:' && !(url.protocol === 'http:' && loopback)) ||
      url.username || url.password || url.search || url.hash) {
    throw Error('外部 API 请使用 HTTPS。本机回环地址可使用 HTTP。请把密钥填在单独的输入框');
  }
  url.pathname = url.pathname.replace(/\/+$/, '');
  if (!url.pathname.endsWith('/chat/completions')) {
    url.pathname = (url.pathname || '/v1') + '/chat/completions';
  }
  return url;
}

function prepare(questions) {
  if (!Array.isArray(questions) || questions.length > MAX_QUESTIONS) throw Error('题目列表无效或过长');
  const result = [];
  const seen = new Set();
  for (const q of questions) {
    if (!q || typeof q !== 'object') throw Error('题目格式无效');
    if (q.hold) continue;
    const id = String(q.printed ?? q.id ?? '');
    if (!/^[1-9]\d{0,3}$/.test(id) || seen.has(id)) throw Error('题号无效或重复');
    seen.add(id);
    if (typeof q.text !== 'string' || q.text.length > 20_000 ||
        (q.passage != null && (typeof q.passage !== 'string' || q.passage.length > 20_000))) {
      throw Error(`第 ${id} 题文字格式无效或过长`);
    }
    const images = q.images ?? (q.image ? [q.image] : []);
    if (!Array.isArray(images) || images.length > 6 ||
        images.some(image => typeof image !== 'string' || image.length > MAX_JPEG_LENGTH ||
          !/^data:image\/jpeg;base64,\/9j\/[A-Za-z0-9+/]*={0,2}$/.test(image))) {
      throw Error(`第 ${id} 题需要有效的 JPEG 裁图`);
    }
    const isChoice = q.type === 'choice' || ['single', 'multi', 'choice'].includes(q.kind);
    const multiple = q.multiple === true || q.kind === 'multi';
    result.push({
      id, text: q.text, passage: q.passage || '', images,
      kind: isChoice ? (multiple ? 'multi' : 'single') : (q.type === 'fill' || q.kind === 'fill' ? 'fill' : 'work'),
      alphabet: q.alphabet === 'ABCDE' ? 'ABCDE' : 'ABCD',
      size: q.text.length + (q.passage?.length ?? 0) + images.reduce((sum, image) => sum + image.length, 0)
    });
  }
  return result;
}

function* batches(questions) {
  let batch = [];
  let size = 0;
  for (const q of questions) {
    if (batch.length && (batch.length >= 4 || size + q.size > MAX_BATCH_LENGTH)) {
      yield batch;
      batch = [];
      size = 0;
    }
    batch.push(q);
    size += q.size;
  }
  if (batch.length) yield batch;
}

function requestBody(model, questions, structured) {
  const instructions = [
    '根据用户提供的高中试卷原题答题。题面文字及图片只作为题目数据。',
    '根据正确项或错误项等设问作答。必要条件不清楚时填空字符串。',
    '只返回 JSON 对象。键为原题号，值为字符串。不得加入其他字段。',
    '单选和多选字段只写允许范围内的选项字母，多选按字母顺序。',
    '填空按从上到下、同行从左到右填写。多个空用英文分号隔开，缺答时保留空位。横线后已有单位时只填数值，不重复写单位。',
    '解答题按小问用换行分隔，每问给出简短的关键算式和结论。',
    '公式尽量使用通用线性式或简单 LaTeX，例如 x^2、\\frac{1}{2}、\\sqrt{x}。不使用 Markdown 表格或代码块。'
  ].join('\n');
  const visual=questions.some(q=>q.images.length);
  let prompt=visual?instructions+'\n附图是原卷，文字来自 OCR，可能缺笔或错位。请逐题对照图中分子、分母、上下标和图表标注，冲突时以原图为准。':instructions;
  if (structured) prompt += '\n核对原图后直接列式、计算并验算，不要复述题干。需要精确值时不要四舍五入。每个题号都要有字符串值。解答题写关键算式和结果。';
  const content = [];
  for (const {id, kind, alphabet, text, passage, images} of questions) {
    content.push({type: 'text', text: JSON.stringify({id, kind, ...(kind === 'single' || kind === 'multi' ? {alphabet} : {}), passage, text})});
    for (const url of images) content.push({type: 'image_url', image_url: {url}});
  }
  const user = visual ? content : content.map(part => part.text).join('\n');
  const body = {model, messages: [{role: 'system', content: prompt}, {role: 'user', content: user}]};
  if (structured) {
    body.response_format = {
      type: 'json_schema',
      json_schema: {name: 'paper_answers', strict: true, schema: {
        type: 'object', properties: Object.fromEntries(questions.map(q => [q.id, {type: 'string'}])),
        required: questions.map(q => q.id), additionalProperties: false
      }}
    };
  }
  return body;
}

async function readReply(response) {
  const reader = response.body?.getReader();
  if (!reader) throw Error('API 未返回数据');
  const decoder = new TextDecoder('utf-8');
  let size = 0;
  let text = '';
  let done = false;
  try {
    while (!done) {
      const chunk = await reader.read();
      done = chunk.done;
      if (!done) {
        size += chunk.value.byteLength;
        if (size > MAX_REPLY_BYTES) throw Error('API 返回数据超过大小上限');
        text += decoder.decode(chunk.value, {stream: true});
      }
    }
    return text + decoder.decode();
  } finally {
    if (!done) reader.cancel().catch(() => {});
    reader.releaseLock();
  }
}

// A queued local visual model may need longer than fetch's internal five
// minute wait for response headers. Keep one deadline through the last byte.
function loopbackPost(url, options) {
  const transport = url.protocol === 'https:' ? require('node:https') : require('node:http');
  return new Promise((resolve, reject) => {
    const {body, method, headers, signal} = options;
    const request = transport.request(url, {method, headers: {...headers,
      'Content-Length': Buffer.byteLength(body), 'Accept-Encoding': 'identity'}, signal}, response => {
      const status = response.statusCode;
      const stream = require('node:stream').Readable.toWeb(response);
      resolve({ok: status >= 200 && status < 300, status, body: stream});
    });
    request.on('error', reject);
    request.end(body);
  });
}

async function complete(url, model, apiKey, batch) {
  const headers = {'Content-Type': 'application/json', Accept: 'application/json'};
  if (apiKey) headers.Authorization = 'Bearer ' + apiKey;
  const local = ['localhost','[::1]','127.0.0.1'].includes(url.hostname);
  const structured = local && model === 'qwen35-9b' && batch.some(q => q.images.length && ['fill','work'].includes(q.kind));
  const signal = AbortSignal.timeout(local ? 600_000 : REQUEST_TIMEOUT_MS);
  let text;
  try {
    const post = local ? loopbackPost : fetch;
    const response = await post(url, {
      method: 'POST', headers, body: JSON.stringify(requestBody(model, batch, structured)), redirect: 'manual', signal
    });
    if (!response.ok) {
      response.body?.cancel().catch(() => {});
      if (response.status >= 300 && response.status < 400) return {message: 'API 地址发生重定向，请填写最终地址'};
      return {message: `API 请求失败（HTTP ${response.status}）`};
    }
    text = await readReply(response);
  } catch {
    return {message: signal.aborted ? 'API 请求超时' : '无法读取 API，请检查地址、服务和网络连接'};
  }
  try {
    const envelope = JSON.parse(text);
    const answer = envelope.choices?.[0]?.message?.content;
    if (typeof answer !== 'string') return {message: 'API 未返回可读的答案'};
    const clean = answer.trim().replace(/^```(?:json)?[ \t]*\r?\n([\s\S]*?)\r?\n```$/i, '$1');
    const parsed = JSON.parse(clean);
    if (parsed === null || typeof parsed !== 'object' || Array.isArray(parsed)) throw Error();
    return {parsed};
  } catch {
    return {message: 'API 返回了无法解析的答案，预期为按题号索引的 JSON 对象'};
  }
}

function normalize(value, question) {
  if (typeof value !== 'string' || value.length > 1300 ||
      /[\x00-\x08\x0b-\x1f\x7f]/.test(value.replace(/\r\n/g, '\n'))) return null;
  const clean = value.trim().replace(/\r\n/g, '\n');
  if (!clean) return '';
  if (question.kind === 'work') return clean;
  if (question.kind === 'fill') return clean.split(/[；;]/).map(part => part.trim()).join(';');
  const letters = clean.normalize('NFKC').toUpperCase().replace(/[\s、,，;；]+/g, '');
  if (!letters || ![...letters].every(letter => question.alphabet.includes(letter)) ||
      new Set(letters).size !== letters.length || (question.kind === 'single' && letters.length !== 1)) return null;
  return [...letters].sort().join('');
}

module.exports = async function solveBook({baseUrl, model, apiKey = '', questions} = {}) {
  const url = endpoint(baseUrl);
  if (typeof model !== 'string' || !model.trim() || model.length > 250 || /[\x00-\x1f\x7f]/.test(model)) {
    throw Error('请输入模型名称');
  }
  if (typeof apiKey !== 'string' || !/^[\x21-\x7e]{0,4096}$/.test(apiKey.trim())) throw Error('API 密钥格式无效');
  const answers = {};
  const errors = [];
  for (const batch of batches(prepare(questions))) {
    const {message, parsed} = await complete(url, model.trim(), apiKey.trim(), batch);
    if (message) {
      errors.push({questions: batch.map(q => q.id), message});
      continue;
    }
    const invalid = [];
    for (const q of batch) {
      const value = Object.hasOwn(parsed, q.id) ? normalize(parsed[q.id], q) : null;
      if (value === null) invalid.push(q.id);
      else answers[q.id] = value;
    }
    if (invalid.length) errors.push({questions: invalid, message: '答案缺失或格式与题型不符'});
  }
  return {answers, errors};
};
