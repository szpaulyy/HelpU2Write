import unittest

import cv2
import numpy as np
from PIL import Image

from photo_x import correct, lighting, quadrilateral


def sample():
    gray=np.full((360,540),248,np.uint8)
    for y in range(40,300,29):
        cv2.putText(gray,"1. x + 3 = 5   A. 2   B. 3   C. 4",
                    (45,y),cv2.FONT_HERSHEY_SIMPLEX,.55,35,1,cv2.LINE_AA)
    return gray


class PhotoCorrectionTest(unittest.TestCase):
    def test_scan_and_interior_frame_are_preserved(self):
        gray=sample()
        cv2.rectangle(gray,(38,27),(510,325),45,3)
        page=Image.fromarray(gray).convert('RGB')
        before=page.tobytes()
        result=correct(page)
        self.assertFalse(result.perspective)
        self.assertFalse(result.illumination)
        self.assertFalse(result.glare)
        self.assertEqual(result.page.tobytes(),before)
        np.testing.assert_array_equal(np.reshape(result.metadata()['matrix'],(3,3)),np.eye(3))

    def test_perspective_follows_paper_corners(self):
        gray=sample()
        corners=np.float32([[81,35],[584,91],[618,439],[67,408]])
        dest=cv2.getPerspectiveTransform(np.float32([[0,0],[539,0],[539,359],[0,359]]),corners)
        photo=cv2.warpPerspective(gray,dest,(680,480),borderValue=61)
        detected=quadrilateral(photo)
        self.assertIsNotNone(detected)
        self.assertLess(float(np.linalg.norm(detected-corners,axis=1).max()),9)
        result=correct(Image.fromarray(photo).convert('RGB'))
        self.assertTrue(result.perspective)
        self.assertEqual(result.deskew,0)
        mapped=cv2.perspectiveTransform(detected[None],np.reshape(result.matrix,(3,3)))[0]
        w,h=result.page.size
        np.testing.assert_allclose(mapped,[[0,0],[w-1,0],[w-1,h-1],[0,h-1]],atol=.01)

    def test_broad_shadow_and_clipped_hotspot(self):
        gray=sample()
        factor=np.linspace(.49,.92,gray.shape[1])
        dark=(gray*factor).astype(np.uint8)
        normalized,adjusted,flag=lighting(cv2.cvtColor(dark,cv2.COLOR_GRAY2RGB))
        self.assertTrue(adjusted)
        self.assertFalse(flag)
        self.assertLess(abs(int(normalized[170,15,0])-int(normalized[170,-18,0])),18)
        cv2.circle(dark,(227,157),42,255,-1)
        self.assertTrue(lighting(cv2.cvtColor(dark,cv2.COLOR_GRAY2RGB))[2])

    def test_large_camera_roll_on_tight_crop(self):
        page=Image.fromarray(sample()).convert('RGB')
        photo=page.rotate(16,Image.Resampling.BICUBIC,expand=True,fillcolor='white')
        result=correct(photo)
        self.assertFalse(result.perspective)
        self.assertAlmostEqual(result.deskew,-16,delta=.75)
        matrix=np.reshape(result.matrix,(3,3))
        centre=np.array([(photo.width-1)/2,(photo.height-1)/2,1])
        np.testing.assert_allclose(matrix@centre,[(result.page.width-1)/2,(result.page.height-1)/2,1])
        self.assertLess(matrix[0,1],0)


if __name__=='__main__':
    unittest.main()
