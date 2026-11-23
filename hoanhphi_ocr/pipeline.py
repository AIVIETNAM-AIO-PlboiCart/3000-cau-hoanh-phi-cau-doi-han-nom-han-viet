from __future__ import annotations

import copy
import csv
import importlib.metadata
import json
import platform
import shutil
import time
import zipfile
from collections import Counter
from pathlib import Path

from PIL import Image

from .engines import LocalEngines
from .images import extract_page, projection_lines, draw_debug, footnote_rule
from .layout import LAYOUT_VERSION, make_regions, crop_id_for
from .typography import annotate_styles
from .storage import digest, file_hash, read_json, write_json, write_jsonl

RAW_VERSION = "local-raw-v1"
ALL_MODELS = {
    "paddle_han": {"han", "nom", "unknown"},
    "vietocr": {"phien_am", "viet", "quoc_ngu_pending", "unknown"},
    "senocr_zh": {"han", "nom", "unknown"},
    "senocr_vi": {"phien_am", "viet", "quoc_ngu_pending", "unknown"},
    "qwen": {"han", "nom", "phien_am", "viet", "quoc_ngu_pending", "unknown"},
}
KAGGLE_MODELS = ("senocr_zh", "senocr_vi", "qwen")
HF_IDS = {"senocr_zh":"VietAlphaLabs/SenOCR-Zh", "senocr_vi":"VietAlphaLabs/SenOCR-Vi",
          "qwen":"Qwen/Qwen2.5-VL-7B-Instruct"}
PROMPTS = {
    "han":"Chép nguyên văn chữ Hán trong ảnh. Giữ dạng chữ gốc, không chuyển giản thể/phồn thể. Mỗi dòng ảnh một dòng. Không dịch, không bổ sung. Chữ không đọc được ghi □.",
    "nom":"Chép nguyên văn CHỮ NÔM trong ảnh. Không thay bằng chữ Hán gần giống, không chuyển sang tiếng Trung, không dịch hay phiên âm. Chữ không đọc được ghi □. Mỗi dòng ảnh một dòng.",
    "phien_am":"Chép nguyên văn phiên âm Hán–Việt trong ảnh. Giữ dấu thanh và cách viết trong nguồn, không tự sửa thành từ quen thuộc, không dịch. Mỗi dòng ảnh một dòng. Chữ không đọc được ghi □.",
    "viet":"Chép nguyên văn tiếng Việt trong ảnh, giữ dấu và cách viết, mỗi dòng ảnh một dòng. Không dịch lại, không sửa câu, không giải thích. Chữ không đọc được ghi □.",
    "quoc_ngu_pending":"Chép nguyên văn chữ Quốc ngữ trong ảnh, gồm phiên âm và/hoặc dịch nghĩa. Giữ nguyên thứ tự và xuống dòng. Không phân loại, không dịch, không sửa từ hay bổ sung. Chữ không đọc được ghi □.",
    "unknown":"Chép tất cả chữ trong ảnh theo thứ tự dòng, giữ nguyên hệ chữ và xuống dòng. Không dịch, không tự phiên âm hoặc giải thích, không bổ sung. Chữ không đọc được ghi □.",
}


class Project:
    def __init__(self, root, section_id, config_file="book_config.json", settings=None):
        self.root=Path(root).resolve()
        self.config=read_json(self.root/config_file)
        if self.config is None: raise FileNotFoundError(self.root/config_file)
        self.config=copy.deepcopy(self.config)
        self.config.update(settings or {})
        self.pdf=(self.root/self.config["pdf"]).resolve()
        if not self.pdf.is_file(): raise FileNotFoundError(self.pdf)
        if section_id not in self.config["sections"]:
            raise ValueError(f"Phần '{section_id}' không có trong {config_file}: {list(self.config['sections'])}")
        self.section_id=section_id
        self.section=self.config["sections"][section_id]
        self.book_name=self.config.get("book_name",self.config["book_id"])
        base=(self.root/self.config["output_root"]).resolve()
        if not base.is_relative_to(self.root): raise ValueError("output_root phải nằm trong project")
        self.out=base/section_id
        for d in ("01_images","02_layout/lines","02_layout/regions","02_layout/debug","02_layout/state",
                  "03_crops","04_ocr_raw","kaggle_upload","reports"):
            (self.out/d).mkdir(parents=True,exist_ok=True)
        self.overrides_path=self.out/"02_layout/overrides.json"
        if not self.overrides_path.exists(): write_json(self.overrides_path,{"pages":{}})
        self.source_hash=file_hash(self.pdf)
        self.engines=LocalEngines(self.root,self.config)

    def section_of(self,page):
        for name,sec in self.config["sections"].items():
            if sec["pages"][0] <= page <= sec["pages"][1]: return name,sec
        raise ValueError(f"Trang {page} ngoài các phần nội dung; thêm section trong book_config.json nếu cần")

    def page_path(self,page): return self.out/f"01_images/page_{page:04d}.png"
    def layout_path(self,page): return self.out/f"02_layout/regions/page_{page:04d}.json"
    def raw_path(self,model,crop_id): return self.out/f"04_ocr_raw/{model}/{crop_id}.json"

    def crops(self):
        return [c for f in sorted((self.out/"02_layout/regions").glob("page_*.json"))
                for c in read_json(f).get("crops",[])]


def _settings(project):
    return {k:project.config.get(k) for k in ("han_rec_model","detection_max_side","crop_padding",
                                            "latin_role_policy","render_dpi")}


def _previous_record(project,page,section):
    record=read_json(project.out/f"02_layout/state/page_{page-1:04d}.json",{})
    if (record.get("section_id")!=section or record.get("source_sha256")!=project.source_hash
            or record.get("version")!=LAYOUT_VERSION):
        return {}
    return record


def _check_item_context(project,crops):
    """Không OCR/đóng gói bằng mã mục thiếu hoặc hết hiệu lực do trang trước đổi."""
    for page in sorted({c["page"] for c in crops}):
        record=read_json(project.layout_path(page),{})
        section,sec=project.section_of(page)
        if record.get("version")!=LAYOUT_VERSION:
            raise ValueError(f"Chạy prepare lại trang {page} để cập nhật item_id/tên file")
        previous=_previous_record(project,page,section)
        if record.get("spec",{}).get("previous")!=previous.get("state",{}):
            raise ValueError(f"Chạy prepare lại trang {page}: mã mục trang trước đã thay đổi")
        override=record.get("spec",{}).get("override",{})
        manual="continuation" in override or "regions" in override or override.get("skip")
        if page>sec["pages"][0] and not previous and not manual:
            raise ValueError(f"Chưa có layout trang {page-1}. Chạy prepare từ trang {sec['pages'][0]} "
                             f"hoặc chuẩn bị trang trước để xác định item_id nối trang {page}.")
    for crop in crops:
        if not crop["crop_id"].startswith(f"{crop['item_id']}__p{crop['page']:04d}_"):
            raise ValueError("Tên crop chưa chứa item_id; chạy prepare lại")


def prepare(project, pages, section_id=None, detector="paddle", overwrite=False):
    """Phần nối trang dùng chung item_id; crop/raw vẫn tách theo từng trang."""
    if detector not in {"paddle","geometry"}: raise ValueError("detector: paddle hoặc geometry")
    pages=sorted(set(int(p) for p in pages))
    if not pages: raise ValueError("PAGES rỗng")
    overrides=read_json(project.overrides_path,{"pages":{}}).get("pages",{})
    results=[]
    for page in pages:
        section,sec=project.section_of(page)
        if section!=project.section_id: raise ValueError(f"Trang {page} thuộc {section}, không phải phần {project.section_id} của project")
        if section_id and section_id!=project.section_id: raise ValueError(f"section_id={section_id} khác phần của project ({project.section_id})")
        user=overrides.get(str(page),{})
        reason=project.config.get("excluded_pages",{}).get(str(page))
        if reason: user={**user,"skip":True,"reason":reason}
        image_path=project.page_path(page)
        image_meta=read_json(image_path.with_suffix(".json"),{})
        if overwrite or not image_path.exists() or image_meta.get("source_sha256")!=project.source_hash:
            meta=extract_page(project.pdf,page,image_path,project.config["render_dpi"])
            image_meta={**meta,"source_sha256":project.source_hash,"image_sha256":file_hash(image_path),"page":page}
            write_json(image_path.with_suffix(".json"),image_meta)
        previous=_previous_record(project,page,section)
        prev_state=previous.get("state",{})
        spec={"version":LAYOUT_VERSION,"detector":detector,"settings":_settings(project),"section":sec,
              "override":user,"image_sha256":image_meta["image_sha256"],"previous":prev_state}
        fingerprint=digest(spec)
        old=read_json(project.layout_path(page),{})
        if not overwrite and old.get("fingerprint")==fingerprint and all(
                (project.out/c["crop_path"]).exists() and file_hash(project.out/c["crop_path"])==c["crop_sha256"]
                for c in old.get("crops",[])):
            print(f"PDF {page}: giữ {len(old.get('crops',[]))} crop (cache hợp lệ)")
            results.append(old); continue
        image=Image.open(image_path).convert("RGB")
        line_path=project.out/f"02_layout/lines/page_{page:04d}.{detector}.json"
        recognition_settings={k:project.config.get(k) for k in ("han_rec_model","detection_max_side")}
        line_spec=digest({"image":image_meta["image_sha256"],"detector":detector,"settings":recognition_settings,"version":RAW_VERSION})
        legacy_line_spec=digest({"image":image_meta["image_sha256"],"detector":detector,"settings":_settings(project),"version":RAW_VERSION})
        cache=read_json(line_path,{})
        if not overwrite and cache.get("fingerprint") in {line_spec,legacy_line_spec}:
            raw=cache["lines"]
            if cache.get("fingerprint")!=line_spec:
                write_json(line_path,{"fingerprint":line_spec,"lines":raw})
        elif user.get("skip"):
            raw=[]
        else:
            print(f"PDF {page}: phát hiện/đọc sơ bộ ({detector})…",flush=True)
            raw=project.engines.page_lines(image) if detector=="paddle" else projection_lines(image)
            write_json(line_path,{"fingerprint":line_spec,"lines":raw})
        raw=copy.deepcopy(raw)
        rule=footnote_rule(image)
        if rule is not None:
            for line in raw:
                if line["box"][1]>rule:
                    line.setdefault("flags",[]).append("footnote_candidate")
        if project.config.get("latin_role_policy")=="typography":
            annotate_styles(image,raw)
        kept,regions,dropped,state,flags=make_regions(raw,image.size,sec["profile"],page,prev_state,user,
                                                     project.config.get("latin_role_policy","conservative"))
        crops=[]
        for n,r in enumerate(regions,1):
            crop_id=crop_id_for(r["item_id"],page,n,r["region"])
            b=r["box"]; pad=int(project.config["crop_padding"])
            padded=[max(0,b[0]-pad),max(0,b[1]-pad),min(image.width,b[2]+pad),min(image.height,b[3]+pad)]
            crop_path=Path("03_crops")/(crop_id+".png")
            image.crop(tuple(padded)).save(project.out/crop_path)
            crops.append({**r,"crop_id":crop_id,"segment_id":crop_id,"book_id":project.config["book_id"],
                          "section_id":section,"profile":sec["profile"],"page":page,"box":padded,
                          "source_box":b,"crop_path":crop_path.as_posix(),"crop_sha256":file_hash(project.out/crop_path),
                          "source_sha256":project.source_hash,"layout_fingerprint":fingerprint,
                          "provisional":detector=="geometry"})
        record={"schema_version":"1.0","version":LAYOUT_VERSION,"page":page,"section_id":section,
                "profile":sec["profile"],"detector":detector,"fingerprint":fingerprint,"spec":spec,
                "image_path":str(image_path.relative_to(project.out)).replace("\\","/"),
                "image_meta":image_meta,"lines":kept,"dropped_lines":dropped,"crops":crops,
                "flags":flags+(["geometry_preview_only"] if detector=="geometry" else []),"state":state,
                "footnote_rule_y":rule}
        if page>sec["pages"][0] and not previous:
            record["flags"].append("previous_page_not_prepared")
        write_json(project.layout_path(page),record)
        write_json(project.out/f"02_layout/state/page_{page:04d}.json",{
            "version":LAYOUT_VERSION,"section_id":section,"source_sha256":project.source_hash,"state":state,"fingerprint":fingerprint})
        draw_debug(image,kept,crops,dropped,project.out/f"02_layout/debug/page_{page:04d}.png")
        _retire_changed(project,old.get("crops",[]),crops)
        results.append(record)
        print(f"PDF {page}: {len(kept)} dòng, {len(crops)} crop {dict(Counter(c['region'] for c in crops))}")
    _sync_registry(project)
    report(project)
    return results


def _retire_changed(project,old,new):
    by_id={c["crop_id"]:c for c in new}
    current_paths={c["crop_path"] for c in new}
    stamp=time.time_ns()
    for c in old:
        current=by_id.get(c["crop_id"])
        if current and current["crop_sha256"]==c["crop_sha256"]: continue
        for model in ALL_MODELS:
            path=project.raw_path(model,c["crop_id"])
            if path.exists():
                dst=project.out/f"04_ocr_raw/_stale/{stamp}/{model}/{path.name}"
                dst.parent.mkdir(parents=True,exist_ok=True); shutil.move(str(path),str(dst))
        if c["crop_path"] not in current_paths:
            image=(project.out/c["crop_path"]).resolve()
            if image.is_relative_to(project.out) and image.is_file():
                dst=project.out/f"03_crops/_stale/{stamp}/{image.name}"
                dst.parent.mkdir(parents=True,exist_ok=True); shutil.move(str(image),str(dst))


def _sync_registry(project):
    crops=project.crops()
    write_jsonl(project.out/"02_layout/crops.jsonl",crops)
    with open(project.out/"reports/crops.csv","w",encoding="utf-8-sig",newline="") as f:
        fields=["crop_id","page","section_id","item_id","region","n_lines","role_status","crop_path",
                "continuation_of","continuation_status","flags"]
        writer=csv.DictWriter(f,fieldnames=fields,extrasaction="ignore"); writer.writeheader()
        for c in crops: writer.writerow({**c,"flags":";".join(c.get("flags",[]))})


def _local_model_id(project,model):
    return project.config["han_rec_model"] if model=="paddle_han" else "vietocr/vgg_transformer"


def _identity(project,crop,model):
    obj={"crop_sha256":crop["crop_sha256"],"model":model,"model_id":_local_model_id(project,model),
         "version":RAW_VERSION,"region":crop["region"],"crop_id":crop["crop_id"],"item_id":crop["item_id"]}
    for package in (("paddleocr","paddlepaddle") if model=="paddle_han" else ("vietocr","torch")):
        try: obj[package]=importlib.metadata.version(package)
        except importlib.metadata.PackageNotFoundError: obj[package]="missing"
    return digest(obj)


def _valid_result(path,crop,identity=None):
    try: obj=read_json(path,{})
    except (OSError,ValueError): return False
    return (obj.get("status")=="done" and obj.get("crop_sha256")==crop["crop_sha256"]
            and obj.get("crop_id")==crop["crop_id"] and obj.get("item_id")==crop["item_id"]
            and obj.get("region")==crop["region"] and obj.get("page")==crop["page"]
            and (identity is None or obj.get("identity")==identity))


def run_local(project, pages=None, models=("paddle_han","vietocr"), overwrite=False, allow_geometry=False):
    invalid=set(models)-{"paddle_han","vietocr"}
    if invalid: raise ValueError(f"Model local không hợp lệ: {invalid}")
    selected=set(pages) if pages is not None else None
    crops=[c for c in project.crops() if selected is None or c["page"] in selected]
    if any(c.get("source_sha256")!=project.source_hash for c in crops):
        raise ValueError("Crop thuộc phiên bản PDF cũ; chạy prepare lại trước khi OCR")
    if not allow_geometry and any(c.get("provisional") for c in crops):
        raise ValueError("Có crop geometry preview. Chạy prepare(detector='paddle') trước khi OCR chính thức.")
    _check_item_context(project,crops)
    summary={}
    for model in models:
        jobs=[c for c in crops if c["region"] in ALL_MODELS[model]]
        counts=Counter(); consecutive=0
        for c in jobs:
            path=project.raw_path(model,c["crop_id"]); identity=_identity(project,c,model)
            source=project.out/c["crop_path"]
            image_ok=source.is_file() and file_hash(source)==c["crop_sha256"]
            if not overwrite and image_ok and _valid_result(path,c,identity): counts["cached"]+=1; continue
            if path.exists():
                dst=project.out/f"04_ocr_raw/_stale/{time.time_ns()}/{model}/{path.name}"
                dst.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(path,dst)
            obj={"schema_version":"1.0","book_id":project.config["book_id"],"source_sha256":project.source_hash,"crop_id":c["crop_id"],
                 "segment_id":c["crop_id"],"item_id":c["item_id"],"page":c["page"],"region":c["region"],
                 "crop_path":c["crop_path"],"crop_sha256":c["crop_sha256"],"box":c["box"],
                 "model":model,"model_id":_local_model_id(project,model),"identity":identity,
                 "prompt_version":None,"raw_version":RAW_VERSION,"timestamp":time.strftime("%Y-%m-%dT%H:%M:%S%z"),
                 "python":platform.python_version(),"flags":[],"text_raw":"","text":"","lines":[]}
            for key in ("page_item_id","continuation_of","continuation_status"):
                if key in c: obj[key]=c[key]
            start=time.monotonic()
            try:
                if not image_ok: raise ValueError("Ảnh crop đổi/mất sau layout; chạy prepare lại")
                text,lines=project.engines.raw(model,Image.open(source).convert("RGB"))
                flags=[]
                if not text.strip(): flags.append("empty_output")
                if "�" in text: flags.append("replacement_character")
                if "□" in text: flags.append("unreadable_character")
                obj.update(status="needs_review" if flags else "done",text_raw=text,text=text,lines=lines,
                           finish_reason="not_reported",flags=flags)
                consecutive=0
            except Exception as exc:
                obj.update(status="failed",error=repr(exc),finish_reason="error")
                consecutive+=1
            obj["seconds"]=round(time.monotonic()-start,3)
            write_json(path,obj); counts[obj["status"]]+=1
            print(f"{model} {c['crop_id']}: {obj['status']} {obj['seconds']}s",flush=True)
            if consecutive>=3:
                print(f"Dừng {model} sau 3 lỗi liên tiếp; các job chưa chạy còn trong báo cáo."); break
        summary[model]=dict(counts)
    write_json(project.out/"reports/local_last_run.json",summary)
    report(project)
    return summary


def _kaggle_spec(crop,model):
    return {"model":model,"model_id":HF_IDS[model],"region":crop["region"],"crop_sha256":crop["crop_sha256"],
            "prompt_version":"book-raw-v1", "prompt":"OCR:" if model.startswith("senocr") else PROMPTS[crop["region"]],
            "engine":"fp16+cache+fp32fallback" if model.startswith("senocr") else "nf4-fp16",
            "model_revision":"main", "request_schema":"crop-jobs-v1",
            "crop_id":crop["crop_id"],"item_id":crop["item_id"]}


def make_kaggle_zip(project,pages=None,allow_geometry=False):
    selected=set(pages) if pages is not None else None
    crops=[c for c in project.crops() if selected is None or c["page"] in selected]
    if any(c.get("source_sha256")!=project.source_hash for c in crops):
        raise ValueError("Crop thuộc phiên bản PDF cũ; chạy prepare lại trước khi đóng gói")
    if not allow_geometry and any(c.get("provisional") for c in crops):
        raise ValueError("Không gửi geometry preview lên Kaggle. Chạy detector Paddle trước.")
    _check_item_context(project,crops)
    jobs=[]
    for c in crops:
        for model in KAGGLE_MODELS:
            if c["region"] not in ALL_MODELS[model]: continue
            spec=_kaggle_spec(c,model); identity=digest(spec)
            if _valid_result(project.raw_path(model,c["crop_id"]),c,identity): continue
            jobs.append({"crop_id":c["crop_id"],"model":model,"identity":identity,"spec":spec})
    if not jobs:
        print("Không có crop cần chạy Kaggle."); return None
    ids={j["crop_id"] for j in jobs}; selected_crops=[c for c in crops if c["crop_id"] in ids]
    pages=sorted({c["page"] for c in selected_crops})
    target=project.out/f"kaggle_upload/crops_{project.section_id}_p{pages[0]:04d}-{pages[-1]:04d}.zip"
    manifest={"schema_version":"crop-jobs-v1","crop_naming":"item-id-v1","book_id":project.config["book_id"],"section_id":project.section_id,
              "source_sha256":project.source_hash,"created":time.strftime("%Y-%m-%dT%H:%M:%S%z"),"models":HF_IDS,
              "result_path_template":"<model>/<crop_id>.json","jobs":jobs,
              "note":"Dùng NB2 mới hỗ trợ crop-jobs-v1. NB2 Châu bản v08 chưa đọc được schema ba vùng này."}
    temp=target.with_suffix(".zip.tmp")
    with zipfile.ZipFile(temp,"w",zipfile.ZIP_DEFLATED) as z:
        z.writestr("manifest.json",json.dumps(manifest,ensure_ascii=False,indent=2))
        z.writestr("crops.jsonl","".join(json.dumps(c,ensure_ascii=False)+"\n" for c in selected_crops))
        for c in selected_crops:
            source=project.out/c["crop_path"]
            if file_hash(source)!=c["crop_sha256"]: raise ValueError(f"Crop bị đổi: {source}")
            z.write(source,f"crops/{c['crop_id']}.png")
    temp.replace(target)
    print(f"ZIP: {target}\n{len(selected_crops)} crop / {len(jobs)} jobs: {dict(Counter(j['model'] for j in jobs))}")
    return target


def report(project):
    crops=project.crops(); page_records=[read_json(f) for f in sorted((project.out/"02_layout/regions").glob("page_*.json"))]
    result={"book_id":project.config["book_id"],"pages_prepared":[r["page"] for r in page_records],
            "crop_count":len(crops),"by_region":dict(Counter(c["region"] for c in crops)),
            "geometry_preview_pages":[r["page"] for r in page_records if r["detector"]=="geometry"],
            "empty_or_skipped_pages":[r["page"] for r in page_records if not r["crops"]],
            "source_mismatch_pages":[r["page"] for r in page_records if r["image_meta"]["source_sha256"]!=project.source_hash],
            "models":{},"context_changed_pages":[],"missing_previous_pages":[],
            "review_crop_ids":[c["crop_id"] for c in crops if c.get("flags")]}
    for record in page_records:
        prev=_previous_record(project,record["page"],record["section_id"])
        expected=prev.get("state",{})
        if expected!=record["spec"]["previous"]: result["context_changed_pages"].append(record["page"])
        sec=project.config["sections"][record["section_id"]]
        override=record.get("spec",{}).get("override",{})
        if (record["page"]>sec["pages"][0] and not prev and not
                ("continuation" in override or "regions" in override or override.get("skip"))):
            result["missing_previous_pages"].append(record["page"]-1)
    for model,regions in ALL_MODELS.items():
        counts=Counter(); missing=[]
        for c in crops:
            if c["region"] not in regions: continue
            try: obj=read_json(project.raw_path(model,c["crop_id"]),{})
            except (OSError,ValueError): obj={}
            identity=_identity(project,c,model) if model not in KAGGLE_MODELS else digest(_kaggle_spec(c,model))
            source=project.out/c["crop_path"]
            if not source.is_file() or file_hash(source)!=c["crop_sha256"]:
                status="crop_missing_or_changed"
            elif obj.get("crop_sha256")!=c["crop_sha256"] or obj.get("identity")!=identity:
                status="missing_or_stale"
            else: status=obj.get("status","missing_or_stale")
            counts[status]+=1
            if status!="done": missing.append(c["crop_id"])
        result["models"][model]={"counts":dict(counts),"not_done":missing}
    write_json(project.out/"reports/coverage.json",result)
    return result


def show_debug(project,pages,width=1000):
    from IPython.display import display
    for page in pages:
        path=project.out/f"02_layout/debug/page_{page:04d}.png"
        if path.exists():
            im=Image.open(path); im.thumbnail((width,5000))
            print(f"PDF {page}"); display(im)
