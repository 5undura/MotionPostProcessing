# 강의록에서 뽑은 과제 요구사항: 모션 데이터 품질 개선

출처: 9·11·12·13주차 강의록 PDF + 과제 템플릿 PPT(`report/template.pptx`). 원본 PDF는 저장소에 올리지 않음.
정리일: 2026-11-26. 파이널 프로젝트 전체 요구사항(일정, 배점, 서술형 평가)은
`5undura/ActionRecognition-Final` 의 `docs/course_requirements.md` 에 있음.

## 과제 내용 (11주차 71~72쪽)
**Assignment (Enhance the quality of motion data)**
1. **Identify a Problem**: 추출한 3D 키포인트를 **Viser로 시각화**하고, 고치고 싶은 문제를 **최소 1개** 찾는다.
2. **Modify the Python Code**: `p1_2_post_processing.py`를 고쳐 **나만의 후처리 방법**을 구현한다. **어느 부분을 왜 고쳤는지** 설명한다.
3. **Evaluate the Results**: 원본과 개선된 모션을 비교한다. **개선됐는지, 남은 한계는 무엇인지** 논의한다.

**Submission (11주차 72쪽)**: ① 수정한 Python 코드(.py) ② **전·후 비교 시각화(이미지 또는 영상)** ③ 문제·방법·결과를 설명하는 짧은 보고서
**Deadline**: 과제 공지 후 2주

## 과제 템플릿 PPT의 문구 (나중에 받은 것, 위와 조금 다름)
- 제출: Python 코드 (**GitHub 권장**) + **PPT 보고서 최대 4장**
- Data Acquisition: **파이널 프로젝트용으로 고른 영상**에서 3D 모션 추출 (참고 코드 `p1_create_raw_keypoints.py`)
- Problem Identification: 모션을 시각화하고 문제 찾기
- Post-processing: **제공된 후처리 방법을 내 데이터에 적용** + 보너스: 데이터 품질을 높이는 추가 방법 구현
- Results & Evaluation: 후처리 전·후 비교 + 보너스: **Unity 등으로 시각화 개선**
→ 두 문구를 합치면: **제공 코드 적용·비교(필수)** + **내 후처리(11주차 2번 항목 = 사실상 필수, 템플릿에선 보너스)** + Unity(보너스)
→ 그래서 PPT는 4쪽(raw vs 제공 코드)과 5쪽(내 후처리, 한 단계씩)을 둘 다 넣는 지금 구성이 맞음.

## 제공 코드가 하는 일 (11주차 62~64쪽, 9주차 50~53쪽)
- `p1_2_post_processing.py`: `RAW_KEYPOINTS_DIR`의 모든 npz에 후처리 → `data/processed/`에 `_raw.npy`, `_target.npy`, Unity용 `_target.csv`
- "In this example, the **height** is changed." Viser 관련 줄의 주석을 풀면 결과를 3D로 볼 수 있음
- 9주차의 원래 의도: **"Height가 수정된 값이 Raw 입력에 대한 출력 정답(target) 데이터가 된다"**,
  "다양한 process 함수를 추가해 정답 데이터를 만든다 (ex: **Temporal smoothness**, Action Labels)",
  큰 그림은 **Raw 데이터 → MLP → Height 수정 데이터**
- 12주차: 파이널 프로젝트 학습 데이터 폴더에 `_target.npy`(후처리 결과)를 넣어 분류기 입력으로 씀
  → **이 과제의 후처리 결과가 파이널 프로젝트 분류기의 입력이 됨** (raw vs 후처리 입력 비교 실험 가능)

## Unity로 결과 보여주기 (11주차 65~70쪽, 보너스)
1. Unity 프로젝트 설정 → 2. Play 모드에서 모션 CSV 갱신 → 3. 리깅된 캐릭터로 시각화 → 4. 시연 영상 녹화
- 씬: `Assets/Scenes/BlazePose`. "현재 버전에 큰 문제 없음"

## 이 과제 보고서에 적용할 평가 기준 (13주차 83~85쪽, 파이널 보고서 기준이지만 같은 교수님)
- **"모든 선택에는 근거가 있어야 하고, 근거는 실험 결과여야 한다."**
- 우수 보고서가 한 것: 전처리 효과를 실험으로 확인 / 결과가 막히면 다음 가설을 세움 / **실패 원인을 추론** / **시드 여러 개의 평균·편차**
- 우리 PPT에서 대응하는 것: 5쪽 한 단계씩 표(A0~A8), `docs/devlog.md` 의 실패와 원인, 한계 논의
- 아직 없는 것: 실제 영상에서의 결과, '여러 번 반복한 평균·편차' (가짜 데이터의 seed를 바꿔 3번 → 평균±편차로 보고하면 바로 대응 가능)
