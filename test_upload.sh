#!/bin/bash

# 自适应表格解析功能测试脚本
echo "=== OCR 后端自适应表格解析测试 ==="
echo

# 1. 健康检查
echo "1. 健康检查..."
curl -s http://localhost:8000/health
echo -e "\n"

# 2. 测试图片上传和表格解析
echo "2. 测试图片上传和表格解析..."
echo "使用图片: /Users/julian/Documents/手写识别项目/Test/Test1.jpeg"
echo

# 上传图片并解析
response=$(curl -s -F "file=@/Users/julian/Documents/手写识别项目/Test/Test1.jpeg" http://localhost:8000/upload)

# 格式化输出 JSON
echo "响应结果:"
echo "$response" | python3 -m json.tool 2>/dev/null || echo "$response"
echo

# 3. 查看调试图片
echo "3. 调试图片已保存到容器内 /tmp 目录:"
echo "   - 01_threshold.png: 自适应阈值处理结果"
echo "   - 02_morphology.png: 形态学操作结果"
echo "   - 03_perspective_corrected.png: 透视变换拉正后的表格"
echo "   - 04_grid_lines.png: 检测到的网格线"
echo "   - cell_*_*.png: 切分出的单元格图片"
echo

# 4. 查看容器日志
echo "4. 查看处理日志..."
docker compose logs --tail=10
echo

echo "=== 测试完成 ==="
echo
echo "功能说明:"
echo "- 自动检测表格外框位置（形态学 + 边缘检测 + 轮廓近似）"
echo "- 透视变换拉正倾斜的表格"
echo "- 形态学方法提取水平线和垂直线，形成网格"
echo "- 按网格切分单元格"
echo "- 输出结构化数据（品名/规格型号/单位/出租件数/出租数量/备注）"
echo "- 支持随手拍摄的收发料单（不在正中、比例不一致、轻微倾斜）"
echo
echo "调试方法:"
echo "- 查看 /tmp 目录下的调试图片"
echo "- 检查容器日志了解处理过程"
echo "- 调整 table_parser.py 中的参数优化检测效果"
