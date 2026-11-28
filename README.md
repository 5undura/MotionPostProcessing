# Motion Data Post-Processing (AI & ML Assignment 3)

MediaPipe BlazePose로 영상에서 뽑은 3D 관절 좌표의 품질을 후처리로 개선하는 과제.
보고서는 `report/Assignment_3D_motiondata.pptx`, 과제 분석은 [docs/project_notes.md](docs/project_notes.md), 시행착오는 [docs/devlog.md](docs/devlog.md).

```
provided/          교수님 제공 코드 원본 (수정하지 않음)
  scripts/p1_create_raw_keypoints.py   유튜브 영상 → 관절 좌표 npz
  scripts/p1_2_post_processing.py      높이 보정 후처리 (이 과제에서 개선할 파일)
  utils/viser_test.py                  3D 뼈대 시각화 (브라우저 http://localhost:4242)
scripts/           내가 고친/새로 만든 코드
  extract.py         영상 → 3D world 좌표 + 2D 화면 좌표 (data/videos/ → data/raw_keypoints/)
  clip_npz.py        긴 영상의 관절 파일에서 쓸 구간만 잘라 저장
  synthetic.py       정답을 아는 가짜 점프 데이터 (방법 검증용)
  postprocess.py     후처리 (p1_2 개선판): 보간, 튀는 값 제거, 떨림 제거, 뼈 길이 고정, 기울기 보정,
                     디딘 발 고정, 발 접촉 기반 높이. 제공 코드는 provided/에서 그대로 불러와 비교 기준으로 씀
  evaluate.py        제공 코드 vs 내 결과 비교: 지표(metrics.json), 그래프, 비교 영상(compare.mp4)
  ablation.py        한 단계씩 켜는 전·후 비교 실험 (ablation.md, ablation_paper.md, 그림)
  metrics_paper.py   논문 정의 지표 (WHAM jerk·foot sliding, GMD skating ratio, accel error, PA-MPJPE)
  filter_compare.py  떨림 필터 비교: Butterworth와 One Euro (filter_compare.md)
  report_figs.py     PPT용 그림
  make_ppt.py        템플릿(report/template.pptx)을 결과로 채워 PPT 저장
  viser_compare.py   raw / 제공 코드 / 내 결과를 Viser로 나란히 재생 (http://localhost:8080)
  export_unity.py    Unity용 CSV 만들기 (unity/)
  unity_sidebyside.py  Unity 녹화 3개를 가로로 붙여 비교 영상 만들기
  find_videos.py     유튜브 후보 영상 검사 (파이널 프로젝트 영상 고를 때 씀, results/video_search/)
data/raw_keypoints/  추출한 관절 좌표 (원본 영상은 올리지 않음). 그 밖의 data/ 는 스크립트가 다시 만듦
results/           전·후 비교 수치와 그림
unity/             Unity용 CSV, 녹화 원본, 순서 설명
docs/              과제 분석, 시행착오, 조사 기록
```

관련 저장소: 파이널 프로젝트 [ActionRecognition-Final](https://github.com/5undura/ActionRecognition-Final)

## 설치
```bash
python3.11 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

## 실행
저장소에 올린 `data/raw_keypoints/tornado_dJcLrZRc1Bc.npz`(회오리 발차기 영상 전체, 60fps)에서 시작하면 PPT의 숫자와 그림이 다시 만들어진다.
```bash
cd scripts
python clip_npz.py tornado_dJcLrZRc1Bc 115 150 --out tornado_clip   # 고정 카메라 구간 35초
python synthetic.py                                                  # 가짜 점프 데이터
python postprocess.py --only tornado_clip --ground-window 3
python postprocess.py --only synthetic_jump
python evaluate.py                                                   # metrics.json, 그래프, compare.mp4
python ablation.py tornado_clip --ground-window 3
python ablation.py synthetic_jump
python filter_compare.py synthetic_jump
python report_figs.py tornado_clip && python report_figs.py synthetic_jump
python make_ppt.py tornado_clip synthetic_jump                       # report/Assignment_3D_motiondata.pptx
python export_unity.py tornado_clip                                  # unity/*.csv
python viser_compare.py tornado_clip                                 # 3D로 나란히 보기
```
- 실제 영상은 `--ground-window 3`을 줘야 한다 (사람이 앞뒤로 움직여 화면 속 바닥선이 변함). 가짜 데이터는 옵션 없이 돌린다.
- 영상에서 다시 추출하려면 mp4를 `data/videos/`에 두고 `python extract.py` (`--no-mp-smooth`를 주면 MediaPipe 내부 스무딩을 끈 `<이름>_nosmooth.npz`).
- 단계 끄기: `--no-outlier --no-smooth --no-bones --no-level --no-footlock --no-flight`. 선택 옵션: `--filter oneeuro`, `--ballistic`, `--height-m 1.70`.

## 결과 요약 (실제 영상: 회오리 발차기, `results/tornado_clip/`)
- 제공 코드(p1_2)는 서 있을 때 발을 바닥에 세우지만, 점프 4번이 모두 바닥에 붙고(3~7cm) 떨림이 74.5에서 80.4 m/s²로 늘어난다.
- 내 후처리는 단계별로 하나씩 켜며 비교했다 (`results/tornado_clip/ablation.md`). 각 단계는 자기 지표를 줄였고, 점프 높이는 접촉 기반 높이 복원(A8)에서만 살아난다 (17~47cm).
- 다만 뼈 길이 고정과 높이 복원은 가속도 상위 0.1% 값을 다시 키웠다 (A5 359 → 533, A8 536 → 966). 높이 복원은 2D 화면에서 잰 높이의 잡음이 들어오기 때문이다.
- 정답을 아는 가짜 데이터(`results/synthetic_jump/`)로 높이 복원 정확도를 검증했다 (공중 엉덩이 오차 15.5 → 0.7cm).
- PPT의 숫자는 모두 `ablation.json` 기준이다. `metrics.json`(evaluate.py)은 정의가 조금 달라 값이 다르다. 예를 들어 잘린 비율은 ablation이 발 관절 4개 기준(6.75%), metrics.json의 `clamped_pct`가 관절 33개 전체 기준(1.2%)이고, 체공 구간 경계도 한 프레임쯤 다르다.

## Unity 시각화 (보너스)
원본 / 제공 코드 / 내 결과를 Unity BlazePose 씬에서 캐릭터로 재생해 나란히 비교했다 (`results/tornado_clip/unity_compare.mp4`). CSV와 순서는 [unity/README.md](unity/README.md).
