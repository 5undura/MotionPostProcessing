# Unity로 전·후 비교 영상 만들기 (보너스)

교수님 Unity 프로젝트의 BlazePose 씬에 원본 / 제공 코드 / 내 결과 CSV를 차례로 넣어 캐릭터를 움직이고, 같은 카메라로 녹화해서 나란히 붙인다. 셋 다 제공 코드의 `_target.csv`와 같은 형식(frame, landmark, x, y, z, visibility)이라 그대로 읽힌다.

## 준비된 파일 (이 폴더)
| 파일 | 내용 |
|---|---|
| `tornado_clip_jump30_{raw,provided,ours}.csv` | 가장 큰 점프 앞뒤 2초씩, 4초 (30fps). 먼저 이걸로 녹화 |
| `tornado_clip_jump_{raw,provided,ours}.csv` | 같은 구간, 원본 60fps. 30fps 파일이 너무 빨라 보일 때 |
| `tornado_clip_{raw,provided,ours}.csv` | 영상 전체 35초 (60fps, 점프 4번) |
| `tornado_clip_meta.json` | 구간 정보 (원본 27.25~31.25초, 체공 1742~1768프레임) |

이 CSV들은 `scripts/export_unity.py tornado_clip`으로 다시 만들 수 있다.
- raw: 엉덩이가 항상 원점이라 캐릭터가 바닥에 반쯤 묻히고 점프해도 제자리
- provided: 발이 바닥 위에 서지만, 점프하는 순간에도 발이 바닥에 붙음
- ours: 떨림이 줄고 발이 바닥에 서며, 점프할 때 몸이 실제로 뜸

## 순서 (맥북)
### 0. 최신 코드 받기
이 저장소는 커밋 기록을 정리했기 때문에 처음 한 번은 reset이 필요하다 (맥북에 push 안 한 작업이 있으면 먼저 따로 저장).
```
cd ~/MotionPostProcessing
git fetch origin
git checkout main
git reset --hard origin/main
```

### 1. Unity 프로젝트 열기
Unity Hub에서 `AI_ML_UnityProject/AI_ML_Unity_Final/UnityProject`를 열고, Project 창에서 `Assets/Scenes/BlazePose` 씬을 연다.

### 2. CSV 바꿔 끼우기
11주차 강의 순서의 '2) Play 모드에서 모션 CSV 갱신'과 같은 곳이다.
1. Hierarchy에서 캐릭터를 움직이는 오브젝트를 선택하고, Inspector에서 CSV 파일(또는 경로)을 받는 칸을 찾는다.
2. 그 칸이 파일을 끌어 넣는 칸이면 `unity/tornado_clip_jump30_raw.csv`를 Unity의 Assets 폴더로 끌어다 놓고, 그 파일을 칸에 넣는다. 경로를 적는 칸이면 이 CSV의 전체 경로를 넣는다.
3. 찾기 어려우면 Project 창 검색에 `csv`나 `target`을 쳐서 원래 쓰던 `_target.csv`가 어디 있는지 보고, 그 자리를 우리 파일로 바꾼다.

### 3. 녹화 (세 번, 카메라는 그대로)
1. Game 창의 카메라 위치를 정해 두고 세 번 모두 그대로 쓴다 (캐릭터 옆 45도 정도에서 바닥이 보이게).
2. 녹화 방법은 둘 중 하나:
   - 맥 화면 녹화: `Cmd + Shift + 5` → '선택 부분 기록'으로 Game 창만 잡고 Play
   - Unity Recorder: `Window > General > Recorder > Recorder Window` (없으면 Package Manager에서 Unity Recorder 설치) → Movie, MP4
3. raw → provided → ours 순서로 CSV만 바꿔 가며 같은 길이(4초)로 녹화한다.
4. 파일 이름을 `raw.mp4`, `provided.mp4`, `ours.mp4`로 바꿔 `~/MotionPostProcessing/unity/recordings/`에 넣는다.

### 4. 나란히 붙이기
```
cd ~/MotionPostProcessing
source .venv/bin/activate
python scripts/unity_sidebyside.py unity/recordings/raw.mp4 unity/recordings/provided.mp4 unity/recordings/ours.mp4 --still 2.0
```
- `results/tornado_clip/unity_compare.mp4`: 세 영상을 가로로 붙이고 위에 이름을 쓴 비교 영상
- `results/tornado_clip/report/unity_frame.png`: 2초(점프 꼭대기 근처) 정지 화면. 점프가 다른 시각에 보이면 `--still` 값을 바꾼다

### 5. 올리기
```
git add -f results/tornado_clip/unity_compare.mp4 results/tornado_clip/report/unity_frame.png
git commit -m "Unity comparison video"
git pull --rebase
git push
```
push하면 PPT 4쪽에 정지 화면을 넣어 다시 만든다 (`scripts/make_ppt.py`가 `unity_frame.png`가 있으면 그래프 아래에 넣고 설명 줄을 바꾼다). 녹화 원본(`unity/recordings/`)은 올리지 않아도 된다.

## 제출할 때
- PPT 4쪽: Unity 정지 화면 + "Unity BlazePose 씬에서 원본 / 제공 코드 / 내 결과 CSV를 캐릭터로 재생" 문장
- GitHub: `results/tornado_clip/unity_compare.mp4` (비교 영상), `unity/` (CSV와 이 안내)
