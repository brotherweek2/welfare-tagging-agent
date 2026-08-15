# 복지 문서 온톨로지 태깅 파이프라인

서울시 1인가구 복지사업 문서를 LLM으로 구조화 태깅한 파이프라인이다.
팀 프로젝트(SHADOW-AI)에서 본인이 담당한 태깅·검증 구간만 분리한 저장소다.

원 프로젝트는 4인 팀 작업이다. 그래프 순회(PGQL)와 전이 위험 예측 모델은
팀원이 담당했고, 해당 코드는 이 저장소에 포함하지 않는다.

## 담당 범위
- 서울시 복지사업 문서를 분석 필드(access_mode, stimulates_stigma,
  deepens_dependency, fulfills_needs, target_age, status)로 태깅
- 담당 구간 457건(P-0917~P-1374) 직접 태깅 및 검증, 검증 오류 0건
  (팀 전체 태깅 대상 2,403건 = 서울 1,873 + 외부 530 중 본인 담당분)
- enum·스키마 유효성 검증과 원자적 기록·체크포인트 재개 파이프라인 구성
- 태깅 근거를 문서 단위로 남기는 감사(audit) 체계

온톨로지 스키마는 팀이 공동 정의했다. 본인은 이 스키마를 기준으로 담당
구간을 태깅하고 검증 파이프라인을 구성했다.

## 프로젝트 전반 기여 (이 저장소 범위 밖)
아래는 태깅 모듈과 별개로 SHADOW-AI 프로젝트에서 맡은 작업이며, 이
저장소의 코드에는 포함되지 않는다.
- OCI Linux 환경 배포
- Oracle ADB 연동 (Wallet 기반 mTLS 접속)

## 태깅 스키마
낙인(stigma) 5종, 의존(dependency) 5종, 필요(needs) 4종 코드에
접근성(access_mode) 3종, 대상 연령(target_age) 4종을 더한 구조다.
전체 정의는 [`ontology.json`](ontology.json)에 있고, 표준 태깅 예시는
[`gold_examples.json`](gold_examples.json)에 있다. 각 필드가 어떤 제도적
한계(낙인 유발 / 의존 심화 / 연령·지역 불일치 / 중복배제)를 만들어내는지는
[`prompts/tagging_spec.md`](prompts/tagging_spec.md)에 정리했다.

## 파이프라인 구조
빌드타임에 문서를 태깅하고, 런타임 그래프가 그 태그로 제도의 한계를
결정적으로 매칭한다. 벡터 임베딩은 쓰지 않는다.

1. `pipeline/extract_source.py` — 원자료 CSV에서 (담당기관, 정규화제목)
   키로 제도별 원문을 재결합해 추출한다.
2. 분류 — `prompts/tagging_spec.md` 명세에 따라 각 문서를 태깅한다.
   근거는 `_audit`에 문서별로 남긴다.
3. `pipeline/write_batch.py` — enum 유효성을 즉시 검사하고, 문서 1건을
   파일 1건으로 원자적 기록(tmp→os.replace)한다. 체크포인트를 갱신해
   중단돼도 처리 중이던 1건만 잃고 그 지점부터 재개한다.
4. `pipeline/verify_merge.py` — 결과를 병합하고 누락·중복·보존필드·
   스키마/enum·content 품질·근거추적·커버리지 8종을 검사해 리포트를 낸다.

파이프라인 스크립트는 외부 프레임워크 없이 파이썬 표준 라이브러리로만
구현했다.

## 설계 결정

**스키마를 이산 코드로 잡은 이유.** 복지제도는 제도마다 대상과 자격 요건이
명시적으로 정해져 있다. 이 명시적 요건을 자유 서술이나 임베딩으로 뭉개지
않고, 대상 연령·접근성·낙인·의존·필요를 이산 코드로 그대로 옮기는 스키마로
잡았다.

**출력을 JSON으로 구조화한 이유.** LLM이 자유 형식으로 답하면 환각이 섞인다.
출력을 고정된 JSON 스키마(정해진 enum)로 강제해 태깅 결과를 구조화하고 환각
여지를 줄였다.

**중단·재개와 원자적 기록.** 2,400여 건을 한 번에 처리할 수 없어 여러 세션에
나눠 진행해야 했다. 제도 1건을 처리할 때마다 결과를 파일 1개로 원자적으로
기록하고(임시파일 → `os.replace`) 진행 상태를 `checkpoint.json`에 남겨, 중단
되더라도 처리 중이던 1건만 잃고 그 지점부터 재개하도록 했다.

## 한계
- 검증 스크립트가 8종 자동 체크를 수행하지만, 검증 로직 자체의 정확성을
  독립적으로 검증하지는 못했다. 자동 검증이 걸러내지 못하는 오분류가 남아
  있을 수 있다.

## 실행 방법
Python 3.12 기준. 외부 의존성 없음(표준 라이브러리).
원자료 CSV는 `cp949` 인코딩이라 `PYTHONIOENCODING=utf-8`을 설정한다.

```bash
# 1. 제도별 원문 추출 (START COUNT 구간)
python pipeline/extract_source.py 0 20

# 2. 태깅 결과 배치 기록 (data/work/enriched_in.json 입력)
python pipeline/write_batch.py

# 3. 병합 및 검증 리포트
python pipeline/verify_merge.py
```

원자료 CSV(서울 1인가구 포털 공개 데이터)는 `data/raw/`에, 팀 공유 골격
(`programs.json`)은 저장소 루트에 둔다. 둘 다 용량·공유 범위 때문에 이
저장소에는 포함하지 않는다. 골격이 없는 상태에서 `write_batch.py`를 실행하면
안내 메시지를 출력하고 종료한다. 파이프라인 생성물은 `data/work/`에 떨어지며
커밋 대상에서 제외된다. `data/sample/`에 태깅 결과 30건을 대표 샘플로 넣어
출력 형식을 확인할 수 있게 했다.

## 디렉터리 구조
```
ontology.json              태깅 코드·규칙 정의 (단일 원천)
gold_examples.json         표준 태깅 예시
programs.json              제도 골격 (팀 공유, 미포함)
prompts/
  tagging_spec.md          태깅 명세(분류 기준·경계·판단 규칙)
pipeline/
  extract_source.py        CSV 원문 재결합 추출
  write_batch.py           enum 검증 + 원자적 기록 + 체크포인트
  verify_merge.py          병합 + 8종 검증 리포트
data/
  raw/                     원자료 CSV (공개 데이터, 미포함)
  work/                    파이프라인 생성물 (자동 생성, 커밋 제외)
  sample/enriched/         태깅 결과 샘플 30건
```
