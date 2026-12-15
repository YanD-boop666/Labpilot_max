export type Step = {
  id: number
  title: string
  subtitle: string
  description: string
  requirement: string
  deliverable: string
}

export type Experiment = {
  title: string
  course: string
  code: string
  goal: string
  environment: string
  document: string
  deliverables: string[]
}

export const experiment: Experiment = {
  title: 'OpenCV 透视变换实验',
  course: '计算机视觉基础',
  code: 'CV-LAB-03',
  goal: '理解透视变换的基本原理，使用 OpenCV 完成图像区域校正，并对比变换前后的效果。',
  environment: 'Python 3.x · OpenCV · NumPy',
  document: 'OpenCV_透视变换实验指导书.pdf',
  deliverables: ['完整源代码', '原始图像与变换结果图', '关键参数说明', '实验报告'],
}

export const steps: Step[] = [
  {
    id: 1,
    title: '环境准备',
    subtitle: '确认依赖与素材',
    description: '确认 Python、OpenCV 和 NumPy 可用，并准备实验图像。',
    requirement: '运行环境能够导入所需依赖，实验图像位于可读取路径。',
    deliverable: '环境检查结果',
  },
  {
    id: 2,
    title: '图像读取',
    subtitle: '读取并检查输入',
    description: '使用 OpenCV 读取输入图像，检查读取结果和图像尺寸。',
    requirement: '图像读取成功，能够说明原图尺寸。',
    deliverable: '读取代码与运行输出',
  },
  {
    id: 3,
    title: '算法实现',
    subtitle: '构建透视变换',
    description: '选择原图中的四个角点，定义目标平面，计算变换矩阵并生成校正图像。',
    requirement: '源点与目标点一一对应，变换后的图像包含完整目标区域。',
    deliverable: '核心代码、运行日志、变换结果图',
  },
  {
    id: 4,
    title: '运行验证',
    subtitle: '检查效果与参数',
    description: '对比原图和结果图，检查目标尺寸、角点顺序及内容完整性。',
    requirement: '运行无报错，输出尺寸与目标尺寸一致，图像内容无明显裁切。',
    deliverable: '对比图与参数说明',
  },
  {
    id: 5,
    title: '结果整理',
    subtitle: '完成分析材料',
    description: '整理参数、结果对比和问题处理过程，形成实验报告材料。',
    requirement: '提交代码、结果图和实验分析。',
    deliverable: '实验报告大纲及附件清单',
  },
]

export const mockGuideText = `${experiment.title}
实验目标：${experiment.goal}
实验环境：${experiment.environment}
实验任务：使用 OpenCV 读取图像，选择四个角点，计算透视变换矩阵并生成校正图像。
操作步骤：
1. 准备 Python、OpenCV、NumPy 环境
2. 读取实验图像并检查尺寸
3. 选择源点与目标点并实现透视变换
4. 运行程序并检查输出尺寸和图像内容
5. 保存源代码、结果图并完成实验报告
最终提交：${experiment.deliverables.join('、')}`

export const demoStep1Code = `# LABPILOT_DEMO_V1 | Step 1: environment evidence
import sys
import cv2
import numpy as np

print(sys.version.split()[0])
print(cv2.__version__)
print(np.__version__)`

export const demoStep2Code = `# LABPILOT_DEMO_V1 | Step 2: image reading evidence
import cv2

image = cv2.imread("demo_input.png")
print("image_is_none=", image is None)
print("image_shape=", image.shape if image is not None else None) # expected 260x360x3`

export const demoStep3Code = `# LABPILOT_DEMO_V1 | Step 3: deliberately swapped destination corners
import cv2
import numpy as np

image = cv2.imread("demo_input.png")
if image is None:
    raise FileNotFoundError("请把 demo_input.png 放在当前运行目录")

# src: top-left, top-right, bottom-right, bottom-left
src = np.float32([[42, 28], [318, 42], [300, 236], [58, 220]])
# Incorrect: third and fourth points are bottom-left, bottom-right.
dst = np.float32([[0, 0], [480, 0], [0, 320], [480, 320]])

matrix = cv2.getPerspectiveTransform(src, dst)
result = cv2.warpPerspective(image, matrix, (480, 320))
cv2.imwrite("demo_result_bad.png", result)
print("output_size=480x320; point_order=TL,TR,BL,BR")`

export const demoStep4Code = `# LABPILOT_DEMO_V1 | Step 4: verification evidence
import cv2
import numpy as np

image = cv2.imread("demo_input.png")
if image is None:
    raise FileNotFoundError("demo_input.png not found")
src = np.float32([[42, 28], [318, 42], [300, 236], [58, 220]])
dst = np.float32([[0, 0], [480, 0], [480, 320], [0, 320]])
matrix = cv2.getPerspectiveTransform(src, dst)
result = cv2.warpPerspective(image, matrix, (480, 320))
print("output_shape=", result.shape)
print("expected_size=", (320, 480, 3))
print("content_check=", result.size > 0)
cv2.imwrite("demo_result_fixed.png", result)`

export const demoStep5Code = `# LABPILOT_DEMO_V1 | Step 5: report checklist evidence
report = {
    "source_code": "perspective_transform.py",
    "result_image": "demo_result_fixed.png",
    "parameters": "480x320, four ordered corners",
    "reflection": "point order was checked and corrected",
}
print("deliverables_ready=", len(report) == 4)`

export const correctedCode = `# LABPILOT_DEMO_V1 | Step 3: corrected point order
import cv2
import numpy as np

image = cv2.imread("demo_input.png")
if image is None:
    raise FileNotFoundError("demo_input.png not found")
src = np.float32([[42, 28], [318, 42], [300, 236], [58, 220]])
dst = np.float32([[0, 0], [480, 0], [480, 320], [0, 320]])
matrix = cv2.getPerspectiveTransform(src, dst)
result = cv2.warpPerspective(image, matrix, (480, 320))
cv2.imwrite("demo_result_fixed.png", result)
print("output_shape=", result.shape)`

export const reportOutline = [
  '一、实验目标与运行环境',
  '二、透视变换原理与关键参数',
  '三、实现步骤与核心代码说明',
  '四、原图和结果图对比分析',
  '五、遇到的问题、修复过程与收获',
]
