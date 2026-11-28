# Motion Data Post-Processing (AI & ML Assignment 3)

MediaPipe BlazePose로 영상에서 뽑은 3D 관절 좌표를 후처리로 다듬는 과제다.
제공 코드(`p1_2_post_processing.py`)는 프레임마다 발끝을 바닥(y=0)에 맞추는데, 이 방식은 점프할 때도 발을 바닥에 붙이고 떨림은 그대로 둔다. 이 저장소는 그 파일을 고친 후처리(`scripts/postprocess.py`)와, 제공 코드와 내 결과를 같은 입력으로 비교한 실험을 담고 있다.

- 보고서: [report/Assignment_3D_motiondata.pptx](report/Assignment_3D_motiondata.pptx) (PDF: [report/Assignment_3D_motiondata.pdf](report/Assignment_3D_motiondata.pdf))
- 입력 데이터: 유튜브 회오리 발차기 영상([dJcLrZRc1Bc](https://www.youtube.com/watch?v=dJcLrZRc1Bc))에서 뽑은 관절 좌표 `data/raw_keypoints/tornado_dJcLrZRc1Bc.npz`. 원본 영상은 올리지 않았고, 이 파일만 있으면 아래 결과가 모두 다시 만들어진다.
- 과제 분석은 [docs/project_notes.md](docs/project_notes.md), 시행착오는 [docs/devlog.md](docs/devlog.md)에 적었다.
- 관련 저장소: 파이널 프로젝트 [ActionRecognition-Final](https://github.com/5undura/ActionRecognition-Final)

## 빠른 실행

### 1. 설치
Python 3.10~3.12가 필요하다 (3.11과 3.12에서 확인했다. 3.13은 mediapipe가 설치되지 않는다). 저장소는 약 300MB이고, 패키지 설치에는 몇 분 걸린다.

macOS / Linux
```bash
git clone https://github.com/5undura/MotionPostProcessing.git
cd MotionPostProcessing
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Windows (명령 프롬프트)
```bat
git clone https://github.com/5undura/MotionPostProcessing.git
cd MotionPostProcessing
py -3.11 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
set PYTHONUTF8=1
```
Windows는 맥에서만 돌려 봐서 직접 확인하지 못했다. 스크립트가 한글이 들어간 파일을 읽고 쓰기 때문에 `set PYTHONUTF8=1`을 넣었다.

### 2. 결과 전체 다시 만들기
저장소 폴더(README가 있는 곳)에서 아래를 위에서부터 차례로 실행한다. 전부 합쳐 1분이 안 걸린다 (Linux에서 약 25초). 창이 뜨는 명령은 없다.
```bash
python scripts/clip_npz.py tornado_dJcLrZRc1Bc 115 150 --out tornado_clip
python scripts/synthetic.py
python scripts/postprocess.py --only tornado_clip --ground-window 3
python scripts/postprocess.py --only synthetic_jump
python scripts/evaluate.py
python scripts/ablation.py tornado_clip --ground-window 3
python scripts/ablation.py synthetic_jump
python scripts/filter_compare.py synthetic_jump
python scripts/report_figs.py tornado_clip
python scripts/report_figs.py synthetic_jump
python scripts/make_ppt.py tornado_clip synthetic_jump
python scripts/export_unity.py tornado_clip
```

각 줄이 하는 일과 만들어지는 파일은 다음과 같다.

| 명령 | 하는 일 | 만들어지는 파일 |
|---|---|---|
| `clip_npz.py` | 영상 전체 좌표에서 카메라가 고정된 115~150초(35초, 60fps, 점프 4번)만 자른다 | `data/raw_keypoints/tornado_clip.npz` |
| `synthetic.py` | 정답을 아는 가짜 점프 데이터를 만든다 (방법 검증용) | `data/raw_keypoints/synthetic_jump.npz`, `data/synthetic/` |
| `postprocess.py` | 제공 코드와 내 후처리를 둘 다 적용한다 | `data/processed/<이름>_{raw,prof,ours}.npy`, `_ours.csv`, `_info.json` |
| `evaluate.py` | 제공 코드와 내 결과를 비교한 지표, 그래프, 비교 영상 | `results/<이름>/metrics.json`, `*.png`, `compare.mp4` |
| `ablation.py` | 후처리 단계를 하나씩 켜며 전·후 비교 | `results/<이름>/ablation.md`, `ablation_paper.md`, `ablation.json`, `ablation.png`, `ablation_hip.png` |
| `filter_compare.py` | 떨림 필터 비교 (Butterworth와 One Euro) | `results/synthetic_jump/filter_compare.md` |
| `report_figs.py` | PPT에 넣는 그림 | `results/<이름>/report/*.png` |
| `make_ppt.py` | 템플릿(`report/template.pptx`)을 결과로 채운다 | `report/Assignment_3D_motiondata.pptx` |
| `export_unity.py` | Unity용 CSV | `unity/tornado_clip_*.csv` |

- 실제 영상은 `--ground-window 3`을 줘야 한다. 사람이 앞뒤로 움직여서 화면 속 바닥선이 변하기 때문이다. 가짜 데이터는 옵션 없이 돌린다.
- `results/`, `report/`, `unity/`의 결과 파일은 이미 저장소에 들어 있어서, 실행하지 않고도 볼 수 있다. 실행하면 같은 자리에 덮어쓴다.
- 새로 클론해서 돌려 보면 `ablation.md`, `ablation.json`, `metrics.json`, 그림(png), Unity CSV는 올려 둔 것과 똑같이 나온다. `compare.mp4`와 pptx는 내용은 같지만 파일 바이트는 달라진다. `filter_compare.md`는 운영체제에 따라 마지막 자리(0.01)가 다를 수 있다.
- `data/`는 `raw_keypoints`의 npz 두 개만 저장소에 있고, 나머지는 위 명령이 만든다.

## 선택 실행

### 3D로 나란히 보기 (Viser)
```bash
python scripts/viser_compare.py tornado_clip
```
브라우저에서 http://localhost:8080 을 열면 왼쪽부터 raw, 제공 코드, 내 결과가 같이 재생된다. 서버가 계속 떠 있으므로 끝낼 때는 Ctrl+C를 누른다. `postprocess.py`를 먼저 돌려야 한다.

### 다른 영상에서 직접 추출하기
mp4나 mov 파일을 `data/videos/`에 넣고 실행한다 (폴더는 직접 만든다). MediaPipe는 이 단계에서만 쓴다.
```bash
python scripts/extract.py
python scripts/postprocess.py --only <영상 이름>
python scripts/evaluate.py
python scripts/ablation.py <영상 이름>
```
- 결과는 `data/raw_keypoints/<영상 이름>.npz`에 저장된다. 3D world 좌표와 2D 화면 좌표가 같이 들어간다.
- 점프 높이 복원은 2D 화면 좌표를 쓰기 때문에 카메라가 고정된 영상이어야 한다. 긴 영상은 `clip_npz.py`로 고정 구간만 자른다.
- `--no-mp-smooth`를 주면 MediaPipe 내부 스무딩을 끈 `<영상 이름>_nosmooth.npz`가 나온다. 저장소의 `tornado_dJcLrZRc1Bc_nosmooth.npz`가 이렇게 만든 파일이고, 위 실행 순서에서는 쓰지 않는다.

### 후처리 단계 끄기
`postprocess.py`에 `--no-outlier --no-smooth --no-bones --no-level --no-footlock --no-flight`를 주면 해당 단계를 끈다. 그 밖에 `--filter oneeuro`, `--ballistic`, `--height-m 1.70` 옵션이 있다.

### Unity로 보기 (보너스)
raw, 제공 코드, 내 결과를 교수님 Unity 프로젝트의 BlazePose 씬에서 캐릭터로 재생해 나란히 녹화했다. 결과는 [results/tornado_clip/unity_compare.mp4](results/tornado_clip/unity_compare.mp4)다. CSV는 `export_unity.py`가 만들고, Unity에서 불러오고 녹화하는 순서는 [unity/README.md](unity/README.md)에 적었다. 녹화한 영상을 붙이는 `unity_sidebyside.py`는 ffmpeg로 자른 영상이 있어야 해서 빠른 실행에는 넣지 않았다.

## 폴더 구성
```
provided/          교수님 제공 코드 원본 (수정하지 않음)
  scripts/p1_create_raw_keypoints.py   유튜브 영상 → 관절 좌표 npz
  scripts/p1_2_post_processing.py      높이 보정 후처리 (이 과제에서 개선할 파일)
  utils/viser_test.py                  3D 뼈대 시각화
scripts/           내가 고치거나 새로 만든 코드
  extract.py         영상 → 3D world 좌표 + 2D 화면 좌표 (data/videos/ → data/raw_keypoints/)
  clip_npz.py        긴 영상의 관절 파일에서 쓸 구간만 잘라 저장
  synthetic.py       정답을 아는 가짜 점프 데이터 (방법 검증용)
  postprocess.py     후처리 (p1_2 개선판): 보간, 튀는 값 제거, 떨림 제거, 뼈 길이 고정, 기울기 보정,
                     디딘 발 고정, 발 접촉 기반 높이. 제공 코드는 provided/에서 그대로 불러와 비교 기준으로 쓴다
  evaluate.py        제공 코드와 내 결과 비교: 지표, 그래프, 비교 영상
  ablation.py        한 단계씩 켜는 전·후 비교 실험
  metrics_paper.py   논문 정의 지표 (WHAM jerk·foot sliding, GMD skating ratio, accel error, PA-MPJPE)
  filter_compare.py  떨림 필터 비교: Butterworth와 One Euro
  report_figs.py     PPT용 그림
  make_ppt.py        템플릿을 결과로 채워 PPT 저장
  viser_compare.py   raw / 제공 코드 / 내 결과를 Viser로 나란히 재생
  export_unity.py    Unity용 CSV 만들기
  unity_sidebyside.py  Unity 녹화 3개를 가로로 붙여 비교 영상 만들기
  find_videos.py     유튜브 후보 영상 검사 (파이널 프로젝트 영상을 고를 때 썼다. 결과는 results/video_search/)
data/raw_keypoints/  추출한 관절 좌표 (원본 영상은 올리지 않음)
results/           전·후 비교 수치, 그림, 영상
report/            PPT 템플릿과 제출한 PPT
unity/             Unity용 CSV, 녹화 원본, 순서 설명
docs/              과제 분석, 시행착오, 조사 기록
```

## 결과 요약

실제 영상 (회오리 발차기 35초, 점프 4번). 숫자는 [results/tornado_clip/ablation.md](results/tornado_clip/ablation.md)의 A0, A1, A8 줄이다.

| 지표 | raw | 제공 코드 | 내 결과 |
|---|---|---|---|
| 떨림: 관절 가속도 평균 (m/s²) | 74.5 | 80.4 | 18.5 |
| 가속도 상위 0.1% 값 (m/s²) | 2889 | 2972 | 966 |
| 디딘 발 미끄러짐 (cm/s) | 64.3 | 64.3 | 34.8 |
| 뼈 길이 변동 (%) | 17.8 | 18.0 | 0.0 |
| 바닥 아래로 잘린 발 관절 값 (%) | - | 6.75 | 0.0 |
| 서 있을 때 기울기 (도) | 10.3 | 10.3 | 0.7 |
| 점프 4번의 엉덩이 높이 (cm) | - | 6.8 / 6.7 / 6.2 / 3.0 | 29.2 / 47.1 / 16.6 / 36.9 |

- 제공 코드는 서 있을 때 발을 바닥에 세우지만, 점프 4번이 모두 바닥에 붙고(3~7cm) 떨림이 74.5에서 80.4 m/s²로 늘어난다.
- 내 후처리는 단계를 하나씩 켜며 비교했다. 각 단계는 자기 지표를 줄였고, 점프 높이는 접촉 기반 높이 복원(A8)에서만 살아난다 (17~47cm).
- 다만 뼈 길이 고정과 높이 복원은 가속도 상위 0.1% 값을 다시 키웠다 (A5에서 359 → 533, A8에서 536 → 966). 높이 복원은 2D 화면에서 잰 높이의 잡음이 들어오기 때문이다.
- 정답을 아는 가짜 데이터로 높이 복원 정확도를 검증했다. 공중 구간 엉덩이 높이 오차가 15.5cm에서 0.7cm로 줄었다 ([results/synthetic_jump/ablation.md](results/synthetic_jump/ablation.md)).
- PPT의 숫자는 모두 `ablation.json` 기준이다. `metrics.json`(evaluate.py)은 정의가 조금 달라 값이 다르다. 예를 들어 잘린 비율은 ablation이 발 관절 4개 기준(6.75%), metrics.json의 `clamped_pct`가 관절 33개 전체 기준(1.2%)이고, 체공 구간 경계도 한 프레임쯤 다르다.

그림과 영상

| 내용 | 실제 영상 | 가짜 데이터 |
|---|---|---|
| 단계별 지표 막대그래프 | [ablation.png](results/tornado_clip/ablation.png) | [ablation.png](results/synthetic_jump/ablation.png) |
| 단계별 엉덩이 높이 | [ablation_hip.png](results/tornado_clip/ablation_hip.png) | [ablation_hip.png](results/synthetic_jump/ablation_hip.png) |
| 엉덩이 높이, 발 높이 | [hip_height.png](results/tornado_clip/hip_height.png), [foot_height.png](results/tornado_clip/foot_height.png) | [hip_height.png](results/synthetic_jump/hip_height.png), [foot_height.png](results/synthetic_jump/foot_height.png) |
| 떨림과 뼈 길이 | [jitter_bones.png](results/tornado_clip/jitter_bones.png) | [jitter_bones.png](results/synthetic_jump/jitter_bones.png) |
| 점프 최고점 자세 | [jump_peak_pose.png](results/tornado_clip/jump_peak_pose.png) | [jump_peak_pose.png](results/synthetic_jump/jump_peak_pose.png) |
| 뼈대 비교 영상 | [compare.mp4](results/tornado_clip/compare.mp4) | [compare.mp4](results/synthetic_jump/compare.mp4) |
| Unity 캐릭터 비교 | [unity_compare.mp4](results/tornado_clip/unity_compare.mp4), [unity_frame.png](results/tornado_clip/report/unity_frame.png) | - |
| 논문 정의 지표 | [ablation_paper.md](results/tornado_clip/ablation_paper.md) | [ablation_paper.md](results/synthetic_jump/ablation_paper.md) |
| 필터 비교 | - | [filter_compare.md](results/synthetic_jump/filter_compare.md) |

mp4는 GitHub 화면에서 바로 재생되지 않을 수 있다. 그럴 때는 내려받아서 본다.
