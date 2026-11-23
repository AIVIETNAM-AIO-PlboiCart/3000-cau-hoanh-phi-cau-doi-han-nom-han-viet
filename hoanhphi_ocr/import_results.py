"""Nhập raw Kaggle, kiểm tra nguồn/identity/hash trước khi ghi vào dự án."""
from __future__ import annotations

import json
import re
import shutil
import time
import zipfile

from .pipeline import KAGGLE_MODELS, _kaggle_spec, _check_item_context, report
from .storage import digest, file_hash, read_json, write_json


def output_flags(text, finish):
    flags=[]
    if not text.strip(): flags.append('empty_output')
    if '\ufffd' in text: flags.append('replacement_character')
    if re.search(r'(.)\1{15,}',text): flags.append('repeated_character')
    if '\u25a1' in text: flags.append('unreadable_character')
    if finish=='length': flags.append('truncated_by_max_tokens')
    elif finish!='stop': flags.append('unexpected_finish_reason')
    return flags


def import_kaggle_results(project, zip_path, overwrite=False):
    current_crops=project.crops()
    _check_item_context(project,current_crops)
    crops={c['crop_id']:c for c in current_crops}
    counts={'imported':0,'kept_existing_done':0,'rejected':0}
    rejected=[]
    with zipfile.ZipFile(zip_path) as archive:
        for name in archive.namelist():
            if not name.endswith('.json'): continue
            try: obj=json.loads(archive.read(name).decode('utf-8'))
            except (ValueError,UnicodeDecodeError): continue
            if not isinstance(obj,dict) or obj.get('model') not in KAGGLE_MODELS: continue
            model=obj['model']; crop=crops.get(obj.get('crop_id'))
            reason=None
            if not crop: reason='unknown_crop'
            elif (obj.get('book_id')!=project.config['book_id'] or obj.get('source_sha256')!=project.source_hash
                  or crop.get('source_sha256')!=project.source_hash): reason='wrong_source'
            elif obj.get('region')!=crop['region'] or obj.get('crop_sha256')!=crop['crop_sha256']:
                reason='wrong_region_or_crop_hash'
            elif obj.get('item_id')!=crop['item_id'] or obj.get('page')!=crop['page']:
                reason='wrong_item_or_page'
            elif obj.get('identity')!=digest(_kaggle_spec(crop,model)): reason='wrong_identity'
            elif obj.get('model_id')!=_kaggle_spec(crop,model)['model_id']: reason='wrong_model_id'
            elif not (project.out/crop['crop_path']).is_file() or file_hash(project.out/crop['crop_path'])!=crop['crop_sha256']:
                reason='local_crop_changed'
            elif obj.get('status') not in {'done','needs_review','truncated','failed'}: reason='invalid_status'
            elif obj.get('status')=='done' and (not isinstance(obj.get('text_raw'),str)
                    or output_flags(obj['text_raw'],obj.get('finish_reason'))): reason='invalid_done_output'
            if reason:
                counts['rejected']+=1; rejected.append({'file':name,'reason':reason}); continue
            path=project.raw_path(model,crop['crop_id'])
            old=read_json(path,{})
            if not overwrite and old.get('status')=='done' and old.get('identity')==obj['identity'] \
                    and old.get('crop_sha256')==crop['crop_sha256']:
                counts['kept_existing_done']+=1; continue
            if path.exists():
                backup=project.out/f"04_ocr_raw/_stale/import_{time.time_ns()}/{model}/{path.name}"
                backup.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(path,backup)
            write_json(path,obj); counts['imported']+=1
    result={**counts,'rejected_files':rejected,'zip_path':str(zip_path)}
    write_json(project.out/'reports/kaggle_import.json',result)
    report(project)
    print(counts)
    return result
