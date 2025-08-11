# OCR 后端 - 自适应表格解析

这是一个基于 FastAPI 的 OCR 后端服务，专门用于解析收发料单表格。支持随手拍摄的图片，能够自动检测表格位置、进行透视变换拉正、智能切分单元格。

## 功能特性

### 🎯 自适应表格解析
- **自动检测表格外框**：使用 OpenCV 形态学操作 + 边缘检测 + 轮廓近似
- **透视变换拉正**：将倾斜、变形的表格自动拉正为矩形
- **智能网格检测**：分别提取水平线和垂直线，形成精确的单元格网格
- **结构化输出**：按行组装数据，包含 ["品名", "规格型号", "单位", "出租件数", "出租数量", "备注"]

### 📱 支持随手拍摄
- 图片不在正中 ✅
- 比例不一致 ✅  
- 轻微倾斜 ✅
- 光线不均匀 ✅

### 🔧 可调参数
- `MIN_TABLE_AREA`: 最小表格面积
- `MIN_LINE_LENGTH`: 最小线条长度
- `KERNEL_SIZE`: 形态学核大小
- `SCALE_FACTOR`: 图片放大倍率
- `MIN_CELL_WIDTH/HEIGHT`: 最小单元格尺寸

## 快速开始

### 1. 启动服务

```bash
# 使用 Docker Compose
docker compose up -d --build

# 或本地运行
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### 2. 健康检查

```bash
curl http://localhost:8000/health
# 返回: {"ok": true}
```

### 3. 上传图片解析

```bash
curl -F "file=@/path/to/your/receipt.jpg" http://localhost:8000/upload
```

### 4. 运行测试脚本

```bash
chmod +x test_upload.sh
./test_upload.sh
```

## API 接口

### POST /upload

**请求参数：**
- `file`: 图片文件（支持 jpg, png, jpeg）

**响应格式：**
```json
{
  "head_tail": {
    "单号": "识别结果",
    "日期": "识别结果",
    "承租单位": "识别结果",
    "经办人": "识别结果",
    "备注": "识别结果"
  },
  "table_detail": [
    {
      "品名": "识别结果",
      "规格型号": "识别结果", 
      "单位": "识别结果",
      "出租件数": "识别结果",
      "出租数量": "识别结果",
      "备注": "识别结果"
    }
  ],
  "debug_info": {
    "image_shape": [高度, 宽度, 通道数],
    "rows_detected": 检测到的行数,
    "debug_images_saved": "调试图片保存位置"
  }
}
```

## 调试功能

### 调试图片
服务会自动保存处理过程中的中间图片到 `/tmp` 目录：

- `01_threshold.png`: 自适应阈值处理结果
- `02_morphology.png`: 形态学操作结果  
- `03_perspective_corrected.png`: 透视变换拉正后的表格
- `04_grid_lines.png`: 检测到的网格线
- `cell_*_*.png`: 切分出的单元格图片

### 查看调试图片

```bash
# 查看容器内的调试图片
docker exec backend-backend-1 ls -la /tmp/

# 复制调试图片到本地
docker cp backend-backend-1:/tmp/01_threshold.png ./debug/
```

### 查看日志

```bash
# 查看容器日志
docker compose logs -f

# 查看最近的日志
docker compose logs --tail=50
```

## 参数调优

### 表格检测参数

在 `app/table_parser.py` 中调整：

```python
# 可调参数
MIN_TABLE_AREA = 10000  # 最小表格面积，增大可过滤小区域
MIN_LINE_LENGTH = 50    # 最小线条长度，增大可过滤短线条
KERNEL_SIZE = 3         # 形态学核大小，增大可连接更多断线
SCALE_FACTOR = 2.0      # 图片放大倍率，增大可提高OCR精度
MIN_CELL_WIDTH = 30     # 最小单元格宽度
MIN_CELL_HEIGHT = 20    # 最小单元格高度
DEBUG_MODE = True       # 调试模式，保存中间结果
```

### 模板区域配置

在 `app/template_regions.json` 中配置头部/尾部字段的坐标：

```json
{
  "head_tail": {
    "单号": [50, 30, 350, 70],
    "日期": [400, 30, 600, 70],
    "承租单位": [50, 80, 350, 120],
    "经办人": [400, 80, 600, 120],
    "备注": [50, 130, 600, 170]
  },
  "table": [50, 200, 1200, 800]
}
```

## 技术架构

### 核心算法

1. **表格轮廓检测**
   - 自适应阈值处理
   - 形态学闭运算连接断线
   - 轮廓检测和四边形近似

2. **透视变换**
   - 角点排序（左上、右上、右下、左下）
   - 计算透视变换矩阵
   - 应用变换拉正表格

3. **网格线检测**
   - 水平线检测（形态学开运算）
   - 垂直线检测（形态学开运算）
   - 线条位置提取和排序

4. **单元格切分**
   - 按网格交点切分
   - 尺寸验证和过滤
   - 图片预处理（放大、增强）

### 文件结构

```
backend/
├── app/
│   ├── main.py              # FastAPI 主入口
│   ├── ocr_utils.py         # OCR 工具函数
│   ├── table_parser.py      # 自适应表格解析器
│   └── template_regions.json # 模板区域配置
├── requirements.txt         # Python 依赖
├── Dockerfile              # Docker 镜像配置
├── docker-compose.yml      # Docker Compose 配置
├── test_upload.sh          # 测试脚本
└── README.md               # 说明文档
```

## 故障排除

### 常见问题

1. **表格检测失败**
   - 检查 `MIN_TABLE_AREA` 参数
   - 查看 `01_threshold.png` 和 `02_morphology.png`
   - 调整 `KERNEL_SIZE` 参数

2. **透视变换异常**
   - 检查表格轮廓是否为四边形
   - 查看 `03_perspective_corrected.png`
   - 调整轮廓近似参数

3. **网格线检测不准确**
   - 查看 `04_grid_lines.png`
   - 调整 `MIN_LINE_LENGTH` 参数
   - 检查形态学核大小

4. **OCR 识别率低**
   - 增大 `SCALE_FACTOR` 参数
   - 检查单元格图片质量
   - 调整图片预处理参数

### 性能优化

- 关闭 `DEBUG_MODE` 可提高处理速度
- 调整 `SCALE_FACTOR` 平衡精度和速度
- 使用 GPU 版本的 PaddleOCR（如果可用）

## 开发计划

- [ ] 集成 PaddleOCR 进行实际文本识别
- [ ] 支持更多表格格式
- [ ] 添加表格类型自动识别
- [ ] 优化网格线检测算法
- [ ] 添加批量处理功能

## 许可证

MIT License
