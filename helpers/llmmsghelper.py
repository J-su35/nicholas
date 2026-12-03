import logging
from typing import Dict, Any, List
import sys
import os
import dataclasses
from pathlib import Path
project_root = Path(__file__).resolve().parent.parent
if str(project_root) not in sys.path:
    sys.path.append(str(project_root))

from models.logmodel import LLMMessage
from models.models import UserInput

def llmmsgparse(
    *,
    userinput : UserInput = None,
    dict_sources: List[Dict[str, Any]] = None,
    **kwargs
) -> LLMMessage:
    """
    Helper function สำหรับรวมข้อมูลจากหลายๆ Dictionary (เช่น จาก AI response, Prompt config)
    เพื่อประกอบกลับมาเป็นวัตถุ LLMMessage ตัวสมบูรณ์ที่พร้อมใช้งาน
    """
    combined_data = {
        "user_id": userinput.user_id,
        "conversation_id": userinput.conversation_id,
        "user_question": userinput.query
    }    
    for key, value in kwargs.items():
        if key == "model":
            combined_data["model_name"] = value
            
        else:
            combined_data[key] = value    
    if dict_sources:
        for source in dict_sources:
            if not source:
                continue
            for key, value in source.items():
                if key == "model":
                    combined_data["model_name"] = value
                elif key == "text":
                    combined_data["llm_response"] = value
                elif key == "feature_name":
                    combined_data["feature"] = value                
                else:
                    combined_data[key] = value
    valid_fields = {f.name for f in dataclasses.fields(LLMMessage)}
    
    final_kwargs = {
        k: v for k, v in combined_data.items() 
        if k in valid_fields and v is not None
    }

    #output Object ของ LLMMessage 
    try:
        return LLMMessage(**final_kwargs)
    except Exception as e:
        print(f"❌ [build_llm_message] ประกอบโครงสร้างข้อมูลล้มเหลว: {e}")
        raise                    