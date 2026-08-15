# -*- coding: utf-8 -*-
"""data/work/enriched_in.json (enrich된 제도 객체 배열)을 받아
 각 제도를 data/work/enriched/<program_id>.json 으로 원자적 기록 + checkpoint.json 갱신 + run.log append.
 잠긴 필드(program_id, regions)는 골격값과 대조해 검증. enum 유효성 즉시 검사.
 사용: python write_batch.py"""
import json, os, sys
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(BASE)
WORK = os.path.join(ROOT, "data", "work")
ENR = os.path.join(WORK, "enriched")
os.makedirs(ENR, exist_ok=True)

# 잠긴 필드 대조용: 골격 로드
prog_path = os.path.join(ROOT, "programs.json")
if not os.path.exists(prog_path):
    print("programs.json이 필요합니다. 팀 공유 골격 파일이며 저장소에 포함되지 않습니다.")
    print("data/sample/ 의 샘플 출력으로 결과 형식을 확인할 수 있습니다.")
    sys.exit(1)
sk = json.load(open(prog_path, encoding="utf-8"))
skmap = {p["program_id"]: p for p in sk}
onto = json.load(open(os.path.join(ROOT, "ontology.json"), encoding="utf-8"))
STG = {e["id"] for e in onto["stigma_elements"]}
DEP = {e["id"] for e in onto["dependency_elements"]}
NEED = {v["need_id"] for v in onto["limit_to_needs"].values() if isinstance(v, dict)}
ACCESS = {"보편", "선별", "중복배제"}
AGES = {"청년", "중장년", "노인", "전연령"}
STATUS = {"운영중", "종료", "시범"}

def atomic_write(path, obj):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)

batch = json.load(open(os.path.join(WORK, "enriched_in.json"), encoding="utf-8"))

cp_path = os.path.join(WORK, "checkpoint.json")
if os.path.exists(cp_path):
    cp = json.load(open(cp_path, encoding="utf-8"))
else:
    cp = {"total": len(sk), "done": [], "failed": [], "updated_at": None}
done = set(cp["done"])
log = []
errs = []

for obj in batch:
    pid = obj.get("program_id")
    if pid not in skmap:
        errs.append(f"{pid}: 골격에 없음"); continue
    skp = skmap[pid]
    # 잠긴 필드 검증
    if obj.get("regions") != skp["regions"]:
        errs.append(f"{pid}: regions 불일치 골격={skp['regions']} 입력={obj.get('regions')}"); continue
    # enum 검증
    if obj.get("access_mode") not in ACCESS:
        errs.append(f"{pid}: access_mode 무효 {obj.get('access_mode')}"); continue
    ta = obj.get("target_age") or []
    if not ta or not set(ta) <= AGES:
        errs.append(f"{pid}: target_age 무효 {ta}"); continue
    for code in obj.get("stimulates_stigma", []):
        if code not in STG: errs.append(f"{pid}: STG 코드 무효 {code}")
    for code in obj.get("deepens_dependency", []):
        if code not in DEP: errs.append(f"{pid}: DEP 코드 무효 {code}")
    for code in obj.get("fulfills_needs", []):
        if code not in NEED: errs.append(f"{pid}: NEED 코드 무효 {code}")
    st = obj.get("status")
    if st is not None and st not in STATUS:
        errs.append(f"{pid}: status 무효 {st}")
    if not obj.get("content", "").strip():
        errs.append(f"{pid}: content 비어있음")
    # 기록
    atomic_write(os.path.join(ENR, f"{pid}.json"), obj)
    done.add(pid)
    log.append(f"DONE {pid}")

cp["done"] = sorted(done)
cp["updated_at"] = datetime.now(timezone.utc).isoformat()
atomic_write(cp_path, cp)

with open(os.path.join(WORK, "run.log"), "a", encoding="utf-8") as f:
    for l in log:
        f.write(l + "\n")

print(f"wrote {len(log)} programs. total done={len(done)}.")
if errs:
    print("ERRORS:")
    for e in errs:
        print("  " + e)
