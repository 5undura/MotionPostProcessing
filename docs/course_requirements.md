# 강의록에서 뽑은 과제 요구사항: 모션 데이터 품질 개선

출처: 9·11·12·13주차 강의록 PDF와 과제 템플릿 PPT(`report/template.pptx`). 원본 PDF는 저장소에 올리지 않는다.
파이널 프로젝트 전체 요구사항은 `5undura/ActionRecognition-Final`의 `docs/course_requirements.md`에 있다.

## 과제 내용 (11주차 71~72쪽)
Assignment (Enhance the quality of motion data)
1. Identify a Problem: 추출한 3D 키포인트를 Viser로 시각화하고, 고치고 싶은 문제를 최소 1개 찾는다.
2. Modify the Python Code: `p1_2_post_processing.py`를 고쳐 나만의 후처리 방법을 구현한다. 어느 부분을 왜 고쳤는지 설명한다.
3. Evaluate the Results: 원본과 개선된 모션을 비교한다. 개선됐는지, 남은 한계는 무엇인지 논의한다.

Submission (11주차 72쪽): 수정한 Python 코드(.py), 전·후 비교 시각화(이미지 또는 영상), 문제·방법·결과를 설명하는 짧은 보고서
Deadline: 2026-11-30 오후 11:59

## 과제 템플릿 PPT의 문구 (나중에 받은 것, 위와 조금 다름)
- 제출: Python 코드 (GitHub 권장) + PPT 보고서 최대 4장
- Data Acquisition: 파이널 프로젝트용으로 고른 영상에서 3D 모션 추출 (참고 코드 `p1_create_raw_keypoints.py`)
- Problem Identification: 모션을 시각화하고 문제 찾기
- Post-processing: 제공된 후처리 방법을 내 데이터에 적용. 보너스: 데이터 품질을 높이는 추가 방법 구현
- Results & Evaluation: 후처리 전·후 비교. 보너스: Unity 등으로 시각화 개선

두 문구를 합치면 제공 코드 적용·비교가 필수이고, 내 후처리는 11주차 문구로는 본 과제, 템플릿으로는 보너스다. 그래서 PPT에 4쪽(raw vs 제공 코드)과 5쪽(내 후처리, 한 단계씩)을 둘 다 넣었다.

## 제공 코드가 하는 일 (11주차 62~64쪽, 9주차 50~53쪽)
- `p1_2_post_processing.py`: `RAW_KEYPOINTS_DIR`의 모든 npz를 후처리해 `data/processed/`에 `_raw.npy`, `_target.npy`, Unity용 `_target.csv`를 저장한다.
- "In this example, the height is changed." Viser 관련 줄의 주석을 풀면 결과를 3D로 볼 수 있다.
- 9주차의 원래 의도: 높이를 수정한 값이 raw 입력에 대한 정답(target) 데이터가 된다. 여러 process 함수를 추가해 정답 데이터를 만든다 (예: temporal smoothness, action labels).
- 12주차: 파이널 프로젝트 학습 데이터 폴더에 `_target.npy`(후처리 결과)를 넣어 분류기 입력으로 쓴다. 즉 이 과제의 후처리 결과를 파이널 프로젝트 입력으로 쓸 수 있다.

## Unity로 결과 보여주기 (11주차 65~70쪽, 보너스)
1. Unity 프로젝트 설정
2. Play 모드에서 모션 CSV 갱신
3. 리깅된 캐릭터로 시각화
4. 시연 영상 녹화

씬은 `Assets/Scenes/BlazePose`. 실제로 한 순서는 `unity/README.md`에 적었다.

## 보고서에 참고한 기준 (13주차 83~85쪽, 파이널 보고서 기준)
- 모든 선택에는 근거가 있어야 하고, 근거는 실험 결과여야 한다.
- 우수 보고서의 예: 전처리 효과를 실험으로 확인, 결과가 막히면 다음 가설을 세움, 실패 원인을 추론, 시드 여러 개의 평균과 편차.
- 이 과제에서 한 것: 한 단계씩 켜는 표(PPT 5쪽, A0~A8), 실패와 원인 기록(`docs/devlog.md`), 한계 논의.
- 하지 못한 것: 여러 번 반복한 평균과 편차. 가짜 데이터는 시드 하나로만 돌렸다.
