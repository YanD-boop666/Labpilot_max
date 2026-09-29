# LABPILOT_DEMO_V1 | Step 2: image reading evidence
import cv2

image = cv2.imread("demo_input.png")
print("image_is_none=", image is None)
print("image_shape=", image.shape if image is not None else None) # expected 260x360x3