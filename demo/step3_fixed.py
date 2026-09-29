# LABPILOT_DEMO_V1 | Step 3: destination corners match source order
import cv2
import numpy as np

image = cv2.imread("demo_input.png")
if image is None:
    raise FileNotFoundError("请把 demo_input.png 放在当前运行目录")

# src and dst: top-left, top-right, bottom-right, bottom-left
src = np.float32([[42, 28], [318, 42], [300, 236], [58, 220]])
dst = np.float32([[0, 0], [480, 0], [480, 320], [0, 320]])

matrix = cv2.getPerspectiveTransform(src, dst)
result = cv2.warpPerspective(image, matrix, (480, 320))
cv2.imwrite("demo_result_fixed.png", result)
print("output_size=480x320; point_order=TL,TR,BR,BL")
