# -*- coding: utf-8 -*-
"""data/work/enriched/*.json(문형주 담당 457건)을 병합·검증하고 최종 산출:
 - programs_enriched_문형주.json (스키마 일치, _audit 제거)
 - programs_audit_문형주.json (program_id -> _audit)
 - verification_report_문형주.{md,json}
§8 검증: 누락/개수·중복·보존필드·스키마/enum·코드유효·content품질·근거추적·한계커버리지·요약통계."""
import json, os, re
from collections import Counter

BASE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(BASE)
WORK = os.path.join(ROOT, "data", "work")
ENR = os.path.join(WORK, "enriched")

onto = json.load(open(os.path.join(ROOT, "ontology.json"), encoding="utf-8"))
STG = {e["id"] for e in onto["stigma_elements"]}
DEP = {e["id"] for e in onto["dependency_elements"]}
NEED = {v["need_id"] for v in onto["limit_to_needs"].values() if isinstance(v, dict)}
ACCESS = {"보편", "선별", "중복배제"}
AGES = {"청년", "중장년", "노인", "전연령"}
STATUS = {"운영중", "종료", "시범"}
GU25 = {"종로구","중구","용산구","성동구","광진구","동대문구","중랑구","성북구","강북구","도봉구",
        "노원구","은평구","서대문구","마포구","양천구","강서구","구로구","금천구","영등포구","동작구",
        "관악구","서초구","강남구","송파구","강동구"}
REGION_OK = GU25 | {"서울전체", "서울시"}

# 골격(잠긴 필드 대조)
sk = json.load(open(os.path.join(ROOT, "programs.json"), encoding="utf-8"))
skmap = {p["program_id"]: p for p in sk}

# 담당 범위 P-0917~P-1374, P-1019 제외
sk_sorted = sorted(sk, key=lambda p: p["program_id"])
expected = [p["program_id"] for p in sk_sorted if "P-0917" <= p["program_id"] <= "P-1374" and p["program_id"] != "P-1019"]

files = sorted(os.listdir(ENR))
progs = [json.load(open(os.path.join(ENR, f), encoding="utf-8")) for f in files if f.endswith(".json")]
pmap = {p["program_id"]: p for p in progs}

errors, warnings = [], []
REQUIRED = ["program_id","name","content","regions","target_age","access_mode",
            "stimulates_stigma","deepens_dependency","fulfills_needs"]
BOILER = re.compile(r"안녕하세요|선착순|모집인원|모집기간|신청기간|문의|☎|신청링크|회원제|구글폼|forms\.gle|familynet")
HTML = re.compile(r"<[^>]+>|&nbsp;|&amp;|&lt;|&gt;")
EMOJI_BROKEN = re.compile(r"[☎�]|[\U0001F300-\U0001FAFF☀-➿]")

# A. 누락/개수
missing = [pid for pid in expected if pid not in pmap]
extra = [pid for pid in pmap if pid not in expected]
if missing: errors.append(f"A. 누락 {len(missing)}건: {missing[:10]}")
if extra: errors.append(f"A. 범위 외 {len(extra)}건: {extra[:10]}")

# B. 중복
dup = [k for k,v in Counter(p["program_id"] for p in progs).items() if v>1]
if dup: errors.append(f"B. program_id 중복: {dup}")
namereg = Counter((p["name"], tuple(p["regions"])) for p in progs)
for (nm,rg),c in namereg.items():
    if c>1: warnings.append(f"B. 동일(name,regions) {c}건: {nm} {rg}")

for pid, p in pmap.items():
    sP = skmap.get(pid)
    # C. 보존필드
    if sP and p.get("regions") != sP.get("regions"):
        errors.append(f"C. {pid} regions 변경됨 골격={sP.get('regions')} 출력={p.get('regions')}")
    for r in p.get("regions", []):
        if r not in REGION_OK:
            warnings.append(f"C. {pid} regions 비표준값 '{r}'")
    if "source_urls" in p:
        errors.append(f"C. {pid} source_urls 잔존")
    # D. 스키마/enum
    for k in REQUIRED:
        if k not in p: errors.append(f"D. {pid} 필수필드 누락 {k}")
    if p.get("access_mode") not in ACCESS:
        errors.append(f"D. {pid} access_mode 무효 {p.get('access_mode')}")
    ta = p.get("target_age") or []
    if not ta or not set(ta) <= AGES:
        errors.append(f"D. {pid} target_age 무효 {ta}")
    for c in p.get("stimulates_stigma", []):
        if c not in STG: errors.append(f"D. {pid} STG 코드 무효 {c}")
    for c in p.get("deepens_dependency", []):
        if c not in DEP: errors.append(f"D. {pid} DEP 코드 무효 {c}")
    for c in p.get("fulfills_needs", []):
        if c not in NEED: errors.append(f"D. {pid} NEED 코드 무효 {c}")
    st = p.get("status")
    if st is not None and st not in STATUS:
        errors.append(f"D. {pid} status 무효 {st}")
    # E. content 품질
    c = p.get("content","")
    if not c.strip(): errors.append(f"E. {pid} content 비어있음")
    if HTML.search(c): warnings.append(f"E. {pid} HTML/엔티티 잔존")
    if EMOJI_BROKEN.search(c): warnings.append(f"E. {pid} 이모지/깨진문자 잔존")
    if BOILER.search(c): warnings.append(f"E. {pid} 보일러플레이트 잔존")
    if len(c) > 400 or len(c) < 30: warnings.append(f"E. {pid} content 길이 이상치 {len(c)}자")
    # F. 근거 추적
    aud = p.get("_audit", {})
    codes = p.get("stimulates_stigma",[]) + p.get("deepens_dependency",[]) + p.get("fulfills_needs",[])
    for code in codes:
        if code not in aud and not any(code in str(k) for k in aud):
            warnings.append(f"F. {pid} 코드 {code} 근거메모 없음")

# G. 한계 커버리지: 무한계 비율
def no_limit(p):
    return (not p.get("stimulates_stigma") and not p.get("deepens_dependency")
            and p.get("access_mode") != "중복배제" and p.get("regions") == ["서울전체"]
            and (set(p.get("target_age",[])) & {"중장년","전연령"}))
nolimit = [p["program_id"] for p in progs if no_limit(p)]

# H. 요약 통계
acc = Counter(p["access_mode"] for p in progs)
agec = Counter(tuple(p["target_age"]) for p in progs)
stc = Counter(p.get("status") for p in progs)
codefreq = Counter()
for p in progs:
    for c in p.get("stimulates_stigma",[])+p.get("deepens_dependency",[])+p.get("fulfills_needs",[]):
        codefreq[c]+=1
gap = sum(1 for p in progs if not (set(p["target_age"]) & {"중장년","전연령"}))  # 청년/노인 전용=빈틈
hyangotge_face = sum(1 for p in progs if "STG_FaceExposure" in p.get("stimulates_stigma",[]))

# 산출: enriched(_audit 제거) + audit
final, audit = [], {}
for pid in expected:
    p = dict(pmap[pid])
    audit[pid] = p.pop("_audit", {})
    final.append(p)

def atomic(path, obj):
    tmp = path+".tmp"; json.dump(obj, open(tmp,"w",encoding="utf-8"), ensure_ascii=False, indent=2); os.replace(tmp, path)

atomic(os.path.join(WORK, "programs_enriched_문형주.json"), final)
atomic(os.path.join(WORK, "programs_audit_문형주.json"), audit)

status = "❌ 검증 실패" if errors else f"✅ 검증 통과(경고 {len(warnings)}건)"
report = {
    "status": status, "scope": "문형주 담당 P-0917~P-1374 (P-1019 제외)",
    "count_expected": len(expected), "count_output": len(final),
    "errors": errors, "warnings_count": len(warnings), "warnings_sample": warnings[:40],
    "access_mode_dist": dict(acc), "target_age_dist": {str(k):v for k,v in agec.items()},
    "status_dist": {str(k):v for k,v in stc.items()}, "code_freq": dict(codefreq.most_common()),
    "no_limit_count": len(nolimit), "no_limit_ids": nolimit,
    "age_gap_count(청년/노인전용)": gap, "faceexposure_count": hyangotge_face,
}
atomic(os.path.join(WORK, "verification_report_문형주.json"), report)

md = []
md.append(f"# 검증 리포트 — 문형주 (programs_enriched)\n")
md.append(f"**{status}**\n")
md.append(f"- 범위: 문형주 담당 P-0917~P-1374 (P-1019 SKIP 제외)")
md.append(f"- 기대 개수: {len(expected)} / 출력 개수: {len(final)}")
md.append(f"- 오류(C·D 등): {len(errors)}건 / 경고: {len(warnings)}건\n")
md.append("## A. 누락·범위")
md.append(f"- 누락: {len(missing)}건 / 범위 외: {len(extra)}건\n")
md.append("## H. 요약 통계")
md.append(f"- access_mode: {dict(acc)}")
md.append(f"- status: {dict(stc)}")
md.append(f"- 코드별 부여 빈도: {dict(codefreq.most_common())}")
md.append(f"- STG_FaceExposure 부여: {hyangotge_face}건 (대면 기본값 비중)")
md.append(f"- 연령 빈틈(청년/노인 전용, 중장년·전연령 미포함): {gap}건\n")
md.append("## G. 한계 커버리지")
md.append(f"- ②한계 전무(서울전체+무낙인+무의존+중장년/전연령) 제도: {len(nolimit)}건")
md.append("  (서울 현행 데이터 특성상 regions=서울전체가 0이므로 정상적으로 0에 수렴 = 자치구귀속 한계가 항상 잡힘)\n")
if errors:
    md.append("## ❌ 오류 목록"); md += [f"- {e}" for e in errors]
md.append("\n## 경고 표본(최대 40)")
md += [f"- {w}" for w in warnings[:40]]
atomic(os.path.join(WORK, "verification_report_문형주.md"), "\n".join(md))

print(status)
print(f"output {len(final)} programs / expected {len(expected)}")
print(f"errors={len(errors)} warnings={len(warnings)} no_limit={len(nolimit)} age_gap={gap}")
print("access:", dict(acc))
print("codes:", dict(codefreq.most_common()))
if errors:
    print("ERRORS:"); [print("  "+e) for e in errors[:30]]
