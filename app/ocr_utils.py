import json
import os
import cv2
import pytesseract

_use_tesseract = True  # 直接使用 Tesseract

def get_ocr():
    # 直接返回 None，表示使用 Tesseract
    return None

TEMPLATE_PATH = os.path.join(os.path.dirname(__file__), 'template_regions.json')

def ocr_text_with_tesseract(img):
    """使用 Tesseract OCR 识别文本"""
    try:
        # 配置 Tesseract 参数
        custom_config = r'--oem 3 --psm 6 -l chi_sim'
        text = pytesseract.image_to_string(img, config=custom_config)
        return text.strip()
    except Exception as e:
        import logging
        logging.warning(f"Tesseract OCR 失败: {e}")
        return ""

def ocr_head_tail(img):
    """
    识别头部和尾部字段
    """
    try:
        with open(TEMPLATE_PATH, 'r', encoding='utf-8') as f:
            regions = json.load(f)
        result = {}
        
        for field, region in regions.get('head_tail', {}).items():
            try:
                x1, y1, x2, y2 = region
                crop = img[y1:y2, x1:x2]
                
                # 预处理：放大图片提高识别率
                h, w = crop.shape[:2]
                if h > 0 and w > 0:
                    crop = cv2.resize(crop, (w * 2, h * 2))
                
                # 使用 Tesseract
                text = ocr_text_with_tesseract(crop)
                
                result[field] = text if text.strip() else f"[{field}_未识别]"
            except Exception as e:
                import logging
                logging.warning(f"字段 {field} 识别失败: {e}")
                result[field] = f"[{field}_识别错误]"
        
        return result
    except Exception as e:
        import logging
        logging.exception(f"头/尾字段识别异常: {e}")
        return {} 