import json
import os
import cv2
import pytesseract
import numpy as np
import logging

_use_tesseract = True  # 直接使用 Tesseract

def get_ocr():
    # 直接返回 None，表示使用 Tesseract
    return None

def ocr_text_with_tesseract(img):
    """使用 Tesseract OCR 识别文本"""
    try:
        # 配置 Tesseract 参数
        custom_config = r'--oem 3 --psm 6 -l chi_sim'
        text = pytesseract.image_to_string(img, config=custom_config)
        return text.strip()
    except Exception as e:
        logging.warning(f"Tesseract OCR 失败: {e}")
        return ""

TEMPLATE_PATH = os.path.join(os.path.dirname(__file__), 'template_regions.json')
COLUMNS = ["品名", "规格型号", "单位", "出租件数", "出租数量", "备注"]

# 可调参数
MIN_TABLE_AREA = 10000  # 最小表格面积
MIN_LINE_LENGTH = 50    # 最小线条长度
KERNEL_SIZE = 3         # 形态学核大小
SCALE_FACTOR = 2.0      # 图片放大倍率
MIN_CELL_WIDTH = 30     # 最小单元格宽度
MIN_CELL_HEIGHT = 20    # 最小单元格高度
DEBUG_MODE = True       # 调试模式，保存中间结果

def save_debug_image(img, filename):
    """保存调试图片到 /tmp 目录"""
    if DEBUG_MODE:
        try:
            debug_path = f"/tmp/{filename}"
            cv2.imwrite(debug_path, img)
            logging.info(f"调试图片已保存: {debug_path}")
        except Exception as e:
            logging.warning(f"保存调试图片失败: {e}")

def detect_table_contour(img):
    """检测表格外框轮廓"""
    try:
        # 转换为灰度图
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        
        # 自适应阈值处理
        thresh = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, 
                                     cv2.THRESH_BINARY_INV, 11, 2)
        save_debug_image(thresh, "01_threshold.png")
        
        # 形态学操作，连接断开的线条
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (KERNEL_SIZE, KERNEL_SIZE))
        morph = cv2.morphologyEx(thresh, cv2.MORPH_CLOSE, kernel)
        save_debug_image(morph, "02_morphology.png")
        
        # 查找轮廓
        contours, _ = cv2.findContours(morph, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        # 筛选最大的矩形轮廓作为表格
        max_area = 0
        table_contour = None
        
        for contour in contours:
            area = cv2.contourArea(contour)
            if area > MIN_TABLE_AREA:
                # 近似为多边形
                epsilon = 0.02 * cv2.arcLength(contour, True)
                approx = cv2.approxPolyDP(contour, epsilon, True)
                
                # 如果是四边形
                if len(approx) == 4:
                    if area > max_area:
                        max_area = area
                        table_contour = approx
        
        if table_contour is None:
            logging.warning("未检测到表格轮廓，使用全图")
            h, w = img.shape[:2]
            table_contour = np.array([[[0, 0]], [[w, 0]], [[w, h]], [[0, h]]], dtype=np.int32)
        
        return table_contour
    except Exception as e:
        logging.exception(f"表格轮廓检测失败: {e}")
        h, w = img.shape[:2]
        return np.array([[[0, 0]], [[w, 0]], [[w, h]], [[0, h]]], dtype=np.int32)

def order_points(pts):
    """对四个角点进行排序：左上、右上、右下、左下"""
    rect = np.zeros((4, 2), dtype="float32")
    
    # 计算每个点的和与差
    s = pts.sum(axis=1)
    rect[0] = pts[np.argmin(s)]  # 左上
    rect[2] = pts[np.argmax(s)]  # 右下
    
    diff = np.diff(pts, axis=1)
    rect[1] = pts[np.argmin(diff)]  # 右上
    rect[3] = pts[np.argmax(diff)]  # 左下
    
    return rect

def perspective_transform(img, contour):
    """透视变换，将倾斜的表格拉正"""
    try:
        # 获取四个角点
        pts = contour.reshape(4, 2)
        rect = order_points(pts)
        
        # 计算目标矩形的宽度和高度
        (tl, tr, br, bl) = rect
        
        widthA = np.sqrt(((br[0] - bl[0]) ** 2) + ((br[1] - bl[1]) ** 2))
        widthB = np.sqrt(((tr[0] - tl[0]) ** 2) + ((tr[1] - tl[1]) ** 2))
        maxWidth = max(int(widthA), int(widthB))
        
        heightA = np.sqrt(((tr[0] - br[0]) ** 2) + ((tr[1] - br[1]) ** 2))
        heightB = np.sqrt(((tl[0] - bl[0]) ** 2) + ((tl[1] - bl[1]) ** 2))
        maxHeight = max(int(heightA), int(heightB))
        
        # 目标点
        dst = np.array([
            [0, 0],
            [maxWidth - 1, 0],
            [maxWidth - 1, maxHeight - 1],
            [0, maxHeight - 1]
        ], dtype="float32")
        
        # 计算透视变换矩阵
        M = cv2.getPerspectiveTransform(rect, dst)
        
        # 应用透视变换
        warped = cv2.warpPerspective(img, M, (maxWidth, maxHeight))
        
        save_debug_image(warped, "03_perspective_corrected.png")
        return warped
    except Exception as e:
        logging.exception(f"透视变换失败: {e}")
        return img

def detect_grid_lines(img):
    """检测表格网格线，返回水平线和垂直线的交点"""
    try:
        # 转换为灰度图
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        
        # 自适应阈值
        thresh = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, 
                                     cv2.THRESH_BINARY_INV, 11, 2)
        
        # 检测水平线
        horizontal_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (25, 1))
        horizontal_lines = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, horizontal_kernel)
        
        # 检测垂直线
        vertical_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (1, 25))
        vertical_lines = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, vertical_kernel)
        
        # 合并线条
        grid = cv2.addWeighted(horizontal_lines, 1, vertical_lines, 1, 0)
        save_debug_image(grid, "04_grid_lines.png")
        
        # 查找轮廓
        contours, _ = cv2.findContours(grid, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        # 提取水平线和垂直线的位置
        horizontal_positions = []
        vertical_positions = []
        
        for contour in contours:
            x, y, w, h = cv2.boundingRect(contour)
            if w > MIN_LINE_LENGTH:  # 水平线
                horizontal_positions.append(y + h // 2)
            elif h > MIN_LINE_LENGTH:  # 垂直线
                vertical_positions.append(x + w // 2)
        
        # 去重并排序
        horizontal_positions = sorted(list(set(horizontal_positions)))
        vertical_positions = sorted(list(set(vertical_positions)))
        
        # 如果检测到的线条太少，使用等分方法
        if len(horizontal_positions) < 3:
            h, w = img.shape[:2]
            horizontal_positions = [i * h // 10 for i in range(1, 10)]
        
        if len(vertical_positions) < 7:  # 6列需要7条垂直线
            h, w = img.shape[:2]
            vertical_positions = [i * w // 6 for i in range(7)]
        
        return horizontal_positions, vertical_positions
    except Exception as e:
        logging.exception(f"网格线检测失败: {e}")
        h, w = img.shape[:2]
        horizontal_positions = [i * h // 10 for i in range(1, 10)]
        vertical_positions = [i * w // 6 for i in range(7)]
        return horizontal_positions, vertical_positions

def extract_cell_text(cell_img, ocr):
    """从单元格图片中提取文本"""
    try:
        if cell_img.size == 0:
            return ""
        
        # 预处理：放大图片
        h, w = cell_img.shape[:2]
        if h > 0 and w > 0:
            cell_img = cv2.resize(cell_img, (w * int(SCALE_FACTOR), h * int(SCALE_FACTOR)))
        
        # 使用 Tesseract
        return ocr_text_with_tesseract(cell_img)
    except Exception as e:
        logging.warning(f"单元格文本提取失败: {e}")
        return ""

def parse_table_adaptive(img):
    """自适应表格解析主函数"""
    try:
        # 1. 检测表格轮廓
        table_contour = detect_table_contour(img)
        
        # 2. 透视变换拉正
        corrected_img = perspective_transform(img, table_contour)
        
        # 3. 检测网格线
        horizontal_lines, vertical_lines = detect_grid_lines(corrected_img)
        
        # 4. 切分单元格并识别
        ocr = get_ocr()
        details = []
        
        # 确保有足够的线条
        if len(horizontal_lines) < 2 or len(vertical_lines) < 7:
            logging.warning("网格线检测不足，使用默认切分")
            return parse_table_fallback(corrected_img)
        
        # 按行处理
        for i in range(len(horizontal_lines) - 1):
            row_data = {}
            row_start = horizontal_lines[i]
            row_end = horizontal_lines[i + 1]
            
            # 确保行高足够
            if row_end - row_start < MIN_CELL_HEIGHT:
                continue
            
            # 按列处理
            for j in range(len(vertical_lines) - 1):
                if j >= len(COLUMNS):
                    break
                
                col_start = vertical_lines[j]
                col_end = vertical_lines[j + 1]
                
                # 确保列宽足够
                if col_end - col_start < MIN_CELL_WIDTH:
                    continue
                
                # 提取单元格
                cell_img = corrected_img[row_start:row_end, col_start:col_end]
                
                # 保存调试图片
                if DEBUG_MODE and i < 3 and j < 6:  # 只保存前几行前几列的调试图片
                    save_debug_image(cell_img, f"cell_{i}_{j}_{COLUMNS[j]}.png")
                
                # 提取文本
                text = extract_cell_text(cell_img, ocr)
                row_data[COLUMNS[j]] = text
            
            # 过滤空行
            if any(value.strip() for value in row_data.values() if isinstance(value, str) and value not in ["[OCR不可用]", "[OCR错误]"]):
                details.append(row_data)
        
        return details
    except Exception as e:
        logging.exception(f"自适应表格解析失败: {e}")
        return parse_table_fallback(img)

def parse_table_fallback(img):
    """备用表格解析方法（原固定坐标方法）"""
    try:
        h, w = img.shape[:2]
        if h <= 0 or w <= 0:
            return []
        
        col_w = w // 6
        row_h = max(24, min(80, h // 20 if h // 20 > 0 else 40))
        n_rows = max(1, h // row_h)
        details = []
        ocr = get_ocr()
        
        for row in range(n_rows):
            row_data = {}
            for col in range(6):
                cx1 = col * col_w
                cx2 = (col + 1) * col_w if col < 5 else w
                ry1 = row * row_h
                ry2 = (row + 1) * row_h if (row + 1) * row_h < h else h
                cell_img = img[ry1:ry2, cx1:cx2]
                
                if cell_img.size == 0:
                    text = ''
                else:
                    text = extract_cell_text(cell_img, ocr)
                
                row_data[COLUMNS[col]] = text
            
            if any(value.strip() for value in row_data.values() if isinstance(value, str) and value not in ["[OCR不可用]", "[OCR错误]"]):
                details.append(row_data)
        
        return details
    except Exception as e:
        logging.exception(f"备用表格解析失败: {e}")
        return []

def parse_table(img):
    """兼容旧接口的表格解析函数"""
    return parse_table_adaptive(img) 