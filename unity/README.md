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

### 2. CSV 불러오기 (실제로 한 방법)
CSV는 Inspector의 파일 칸이 아니라 `World` 오브젝트의 **Blaze Data Extraction** 스크립트가 폴더째 읽는다 (`Assets/Scripts/MotionDataFile/BlazePoseDataFile.cs`). 이 메뉴는 **Play 모드에서만** 보인다.
1. `unity/unity_play/`에 녹화할 CSV 3개를 둔다: `1_raw.csv`, `2_provided.csv`, `3_ours.csv` (= `tornado_clip_jump30_*.csv`, 4초 120프레임)
2. Unity에서 Play → Hierarchy에서 `World` 선택
3. Inspector의 `CSV Loader: Load CSV File Directory` → `unity/unity_play` 폴더 선택 (폴더 창에서 `Cmd + Shift + G`로 경로 입력)
4. `Select CSV Data` 숫자 칸: 0 = raw, 1 = provided, 2 = ours. 옆의 `Selected File`로 확인
5. 빨간 `reset & play animation` 버튼으로 재생
- Play를 멈추면 불러온 목록이 사라지므로 3번부터 다시 한다.
- 원본(raw)은 엉덩이가 항상 원점(y=0)이라 하체가 바닥에 묻히는 것이 정상이다 (발 높이 −0.93 ~ −0.23 m).

### 3. 녹화 (세 번, 카메라는 그대로)
- 맥 화면 녹화(`Cmd + Shift + 5`)로 숫자 칸만 0 → 1 → 2로 바꿔 가며 세 번 녹화했다.
- 녹화 원본: `unity/recordings/1_raw.mov`, `2_provided.mov`, `3_ours.mov` (화면 전체, 2880×1800)

### 4. 나란히 붙이기
녹화마다 버튼을 누른 시점이 달라서, **앞차기로 다리가 처음 펴지는 프레임**을 기준으로 맞춘 뒤 3.9초씩 잘랐다 (raw 0.68초, provided 0.40초, ours 0.30초부터).
캐릭터 전신이 보이는 **Scene 창 부분**만 잘라 썼다 (Game 창은 다리가 잘림).
```
cd ~/MotionPostProcessing/unity/recordings
ffmpeg -ss 0.68 -i 1_raw.mov      -t 3.9 -vf "crop=1000:660:380:300,fps=30" -an raw.mp4
ffmpeg -ss 0.40 -i 2_provided.mov -t 3.9 -vf "crop=1000:660:380:300,fps=30" -an provided.mp4
ffmpeg -ss 0.30 -i 3_ours.mov     -t 3.9 -vf "crop=1000:660:380:300,fps=30" -an ours.mp4
cd ../..
python scripts/unity_sidebyside.py unity/recordings/raw.mp4 unity/recordings/provided.mp4 unity/recordings/ours.mp4 --still 2.0
```
- `results/tornado_clip/unity_compare.mp4`: 세 영상을 가로로 붙이고 위에 이름을 쓴 비교 영상
- `results/tornado_clip/report/unity_frame.png`: 2초(점프 꼭대기 근처) 정지 화면. 점프가 다른 시각에 보이면 `--still` 값을 바꾼다

### 5. PPT 반영
`python scripts/make_ppt.py tornado_clip synthetic_jump` → `unity_frame.png`가 있으면 4쪽 그래프 아래에 넣고 설명 줄을 바꾼다.
(`data/processed/tornado_clip_info.json`이 필요하다: `clip_npz.py tornado_dJcLrZRc1Bc 115 150 --out tornado_clip` → `postprocess.py --only tornado_clip --ground-window 3`)

## 제출할 때
- PPT 4쪽: Unity 정지 화면 + "Unity BlazePose 씬에서 원본 / 제공 코드 / 내 결과 CSV를 캐릭터로 재생" 문장
- GitHub: `results/tornado_clip/unity_compare.mp4` (비교 영상), `unity/` (CSV, 녹화 원본, 이 안내)
