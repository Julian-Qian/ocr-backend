import os
import logging
from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.requests import Request
import uvicorn
from app.ocr_utils import ocr_head_tail
from app.table_parser import parse_table_adaptive

app = FastAPI()

origins = [
    "http://localhost:5173",
    "http://localhost:3000"
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@app.get("/health")
def health():
    return {"ok": True}

@app.post("/upload")
async def upload(file: UploadFile = File(...)):
    try:
        contents = await file.read()
        import numpy as np
        import cv2
        import tempfile
        from PIL import Image
        
        # 保存到临时文件
        with tempfile.NamedTemporaryFile(delete=False, suffix=".png") as tmp:
            tmp.write(contents)
            tmp_path = tmp.name
        
        # 读取图片
        img = cv2.imdecode(np.frombuffer(contents, np.uint8), cv2.IMREAD_COLOR)
        if img is None:
            raise HTTPException(status_code=400, detail="无法读取图片")
        
        logger.info(f"图片尺寸: {img.shape}")
        
        # 头部/尾部字段识别（保持原有逻辑）
        head_tail = ocr_head_tail(img)
        logger.info(f"头部/尾部字段识别完成: {list(head_tail.keys())}")
        
        # 自适应表格区域识别
        table_detail = parse_table_adaptive(img)
        logger.info(f"表格解析完成，共识别 {len(table_detail)} 行数据")
        
        # 删除临时文件
        os.remove(tmp_path)
        
        return JSONResponse({
            "head_tail": head_tail, 
            "table_detail": table_detail,
            "debug_info": {
                "image_shape": img.shape,
                "rows_detected": len(table_detail),
                "debug_images_saved": "/tmp/ (if DEBUG_MODE=True)"
            }
        })
    except Exception as e:
        logger.exception(f"上传或识别失败: {e}")
        raise HTTPException(status_code=500, detail="图片处理失败") 