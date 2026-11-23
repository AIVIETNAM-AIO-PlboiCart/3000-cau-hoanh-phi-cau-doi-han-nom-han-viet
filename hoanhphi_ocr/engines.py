from __future__ import annotations

import importlib.metadata
import os
import re
import sys
import types
from pathlib import Path

import numpy as np
from PIL import Image

from .storage import read_json, write_json


def is_cjk(char):
    n = ord(char)
    return (0x3400 <= n <= 0x9fff or 0xf900 <= n <= 0xfaff
            or 0x20000 <= n <= 0x323af)


def script_counts(text):
    cjk = sum(is_cjk(c) for c in text)
    latin = sum(c.isalpha() and not is_cjk(c) for c in text)
    return cjk, latin


def merge_rows(lines):
    rows = []
    for line in sorted(lines, key=lambda x: (x["box"][1]+x["box"][3])/2):
        b = line["box"]
        cy, h = (b[1]+b[3])/2, b[3]-b[1]
        if rows and abs(cy-rows[-1]["cy"]) < .45*min(h, rows[-1]["h"]):
            rows[-1]["parts"].append(line)
        else:
            rows.append({"cy": cy, "h": h, "parts": [line]})
    return [sorted(row["parts"], key=lambda x: x["box"][0]) for row in rows]


class LocalEngines:
    def __init__(self, root, config):
        self.root, self.config = Path(root), config
        cache = self.root / ".cache"
        os.environ["PADDLE_PDX_CACHE_HOME"] = str(cache / "paddlex")
        os.environ.setdefault("PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK", "True")
        os.environ["PADDLEOCR_HOME"] = str(cache / "paddleocr")
        os.environ["PADDLE_HOME"] = str(cache / "paddle")
        os.environ["HF_HOME"] = str(cache / "huggingface")
        os.environ["MODELSCOPE_CACHE"] = str(cache / "modelscope")
        self.paddles = {}
        self.vietocr = None

    def _model_dir(self, name):
        base = self.config.get("paddle_model_cache")
        if not base:
            return None
        base = Path(base)
        candidates = [base/name, base/"official_models"/name]
        return next((str(p) for p in candidates if (p/"inference.pdiparams").exists()), None)

    def paddle(self, rec_name):
        if rec_name not in self.paddles:
            # Windows: nạp DLL PyTorch trước Paddle để tránh shm.dll WinError 127.
            if sys.platform == "win32":
                import torch  # noqa: F401
            from paddleocr import PaddleOCR
            kwargs = dict(text_detection_model_name="PP-OCRv5_mobile_det",
                          text_recognition_model_name=rec_name,
                          use_doc_orientation_classify=False, use_doc_unwarping=False,
                          use_textline_orientation=False, enable_mkldnn=False,
                          device="cpu", text_rec_score_thresh=0.0,
                          text_det_limit_side_len=self.config.get("detection_max_side", 2800),
                          text_det_limit_type="max")
            for key, name in [("text_detection_model_dir", "PP-OCRv5_mobile_det"),
                              ("text_recognition_model_dir", rec_name)]:
                directory = self._model_dir(name)
                if directory:
                    kwargs[key] = directory
            self.paddles[rec_name] = PaddleOCR(**kwargs)
        return self.paddles[rec_name]

    def paddle_lines(self, image, rec_name):
        result = self.paddle(rec_name).predict(np.asarray(image.convert("RGB")))[0]
        return [{"box": list(map(int, b)), "text": str(t), "score": float(s)}
                for b, t, s in zip(result["rec_boxes"], result["rec_texts"], result["rec_scores"])]

    def page_lines(self, image):
        """Cả hai pass có ngưỡng rec=0: chữ khó không bị mất vì score thấp."""
        han = self.paddle_lines(image, self.config["han_rec_model"])
        latin = self.paddle_lines(image, "latin_PP-OCRv5_mobile_rec")
        lines = []
        def overlap(a, b):
            x1,y1,x2,y2 = a; u1,v1,u2,v2 = b
            inter = max(0,min(x2,u2)-max(x1,u1))*max(0,min(y2,v2)-max(y1,v1))
            return inter/max(1,min((x2-x1)*(y2-y1),(u2-u1)*(v2-v1)))
        used = set()
        for h in han:
            matches = [(overlap(h["box"], l["box"]), i, l) for i,l in enumerate(latin)]
            score, idx, l = max(matches, default=(0, -1, {"text":"", "score":0}), key=lambda x:x[0])
            if score < .6:
                l = {"text": "", "score": 0}
            else:
                used.add(idx)
            cjk, other = script_counts(h["text"])
            lcjk, lalpha = script_counts(l["text"])
            if cjk >= 1 and cjk/max(cjk+other,1) >= .65 and h["score"] >= .40:
                script, chosen = "cjk", h
            elif lalpha >= 2 and lcjk == 0 and l["score"] >= .45:
                script, chosen = "latin", l
            elif other >= 2 and cjk == 0 and h["score"] >= .6:
                script, chosen = "latin", h
            else:
                script, chosen = "unknown", h
            lines.append({"box": h["box"], "script": script, "text": chosen["text"], "score": chosen["score"],
                          "hyp_han": h, "hyp_latin": l,
                          "flags": ["script_uncertain"] if script == "unknown" else []})
        for idx,l in enumerate(latin):
            if idx not in used and not any(overlap(l["box"], h["box"]) > .6 for h in han):
                cjk,alpha = script_counts(l["text"])
                lines.append({**l,"script":"latin" if alpha >= 2 and not cjk and l["score"] >= .45 else "unknown",
                              "hyp_latin":l,"flags":["latin_pass_only"]})
        return sorted(lines, key=lambda x:(x["box"][1],x["box"][0]))

    def _load_vietocr(self):
        if self.vietocr is not None:
            return self.vietocr
        # VietOCR import gdown cũ có thể yêu cầu pkg_resources.
        try:
            import pkg_resources  # noqa: F401
        except ModuleNotFoundError:
            shim = types.ModuleType("pkg_resources")
            shim.get_distribution = lambda name: types.SimpleNamespace(version=importlib.metadata.version(name), project_name=name)
            sys.modules["pkg_resources"] = shim
        from vietocr.tool.predictor import Predictor
        import requests
        import yaml
        cfg_path = self.root / ".cache/vietocr/vgg_transformer.json"
        cfg = read_json(cfg_path)
        if cfg is None:
            cfg = {}
            for name in ("base.yml", "vgg-transformer.yml"):
                response = requests.get("https://vocr.vn/data/vietocr/config/"+name, timeout=60)
                response.raise_for_status()
                part = yaml.safe_load(response.text)
                if not isinstance(part,dict):
                    raise ValueError("VietOCR config không phải YAML mapping")
                cfg.update(part)
            write_json(cfg_path,cfg)
        cfg = {**cfg, "device":"cpu", "cnn":{**cfg["cnn"], "pretrained":False}}
        weights = self.config.get("vietocr_weights")
        if weights:
            if not Path(weights).is_file():
                raise FileNotFoundError(weights)
        else:
            weights = str(self.root/".cache/vietocr/vgg_transformer.pth")
            if not Path(weights).exists():
                url = cfg["weights"]
                if not url.startswith("https://"):
                    raise ValueError("Cấu hình VietOCR không có URL weights HTTPS")
                target = Path(weights); target.parent.mkdir(parents=True,exist_ok=True)
                tmp = target.with_suffix(".download")
                with requests.get(url,stream=True,timeout=(30,120)) as response:
                    response.raise_for_status()
                    with open(tmp,"wb") as f:
                        for part in response.iter_content(1024*1024): f.write(part)
                tmp.replace(target)
        cfg["weights"] = weights
        self.vietocr = Predictor(cfg)
        return self.vietocr

    def raw(self, model, image):
        if model == "paddle_han":
            lines = self.paddle_lines(image,self.config["han_rec_model"])
            text = "\n".join("".join(l["text"] for l in row) for row in merge_rows(lines))
            return text,lines
        if model != "vietocr": raise ValueError(model)
        vocr = self._load_vietocr()
        # Phát hiện dòng lại trên crop; kết quả nhận dạng của pass Latin không dùng làm phiếu VietOCR.
        boxes = self.paddle_lines(image,"latin_PP-OCRv5_mobile_rec")
        lines, texts = [],[]
        for row in merge_rows(boxes):
            parts=[]
            for l in row:
                x1,y1,x2,y2=l["box"]
                patch=image.crop((max(0,x1-4),max(0,y1-4),min(image.width,x2+4),min(image.height,y2+4)))
                text=str(vocr.predict(patch))
                lines.append({"box":l["box"],"text":text}); parts.append(text)
            texts.append(" ".join(parts))
        return "\n".join(texts),lines
