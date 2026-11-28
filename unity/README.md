# Unity로 전·후 비교 영상 만들기 (보너스)

교수님 Unity 프로젝트의 BlazePose 씬에 원본 / 제공 코드 / 내 결과 CSV를 차례로 넣어 캐릭터를 움직이고, 같은 카메라로 녹화해서 나란히 붙였다. 셋 다 제공 코드의 `_target.csv`와 같은 형식(frame, landmark, x, y, z, visibility)이라 그대로 읽힌다.

## 이 폴더의 파일
| 파일 | 내용 |
|---|---|
| `tornado_clip_jump30_{raw,provided,ours}.csv` | 가장 큰 점프 앞뒤 2초씩, 4초 (30fps). 녹화에 쓴 것 |
| `tornado_clip_jump_{raw,provided,ours}.csv` | 같은 구간, 원본 60fps |
| `tornado_clip_{raw,provided,ours}.csv` | 클립 전체 35초 (60fps, 점프 4번) |
| `tornado_clip_meta.json` | 구간 정보 (클립 기준 27.25~31.25초, 체공 1742~1768프레임) |
| `unity_play/1_raw.csv`, `2_provided.csv`, `3_ours.csv` | Unity가 폴더째 읽도록 `jump30` 파일 3개를 이름만 바꿔 둔 것 |
| `recordings/1_raw.mov`, `2_provided.mov`, `3_ours.mov` | 화면 녹화 원본 |

CSV는 `scripts/export_unity.py tornado_clip`으로 다시 만들 수 있다.
- raw: 엉덩이가 항상 원점이라 캐릭터가 바닥에 반쯤 묻히고 점프해도 제자리다.
- provided: 발이 바닥 위에 서지만, 점프하는 순간에도 발이 바닥에 붙는다.
- ours: 떨림이 줄고 발이 바닥에 서며, 점프할 때 몸이 실제로 뜬다.

## 순서
### 1. Unity 프로젝트 열기
Unity Hub에서 `AI_ML_UnityProject/AI_ML_Unity_Final/UnityProject`를 열고, Project 창에서 `Assets/Scenes/BlazePose` 씬을 연다.

### 2. CSV 불러오기
CSV는 Inspector의 파일 칸이 아니라 `World` 오브젝트의 Blaze Data Extraction 스크립트가 폴더째 읽는다 (`Assets/Scripts/MotionDataFile/BlazePoseDataFile.cs`). 이 메뉴는 Play 모드에서만 보인다.
1. Unity에서 Play를 누르고 Hierarchy에서 `World`를 선택한다.
2. Inspector의 `CSV Loader: Load CSV File Directory`에서 `unity/unity_play` 폴더를 고른다 (폴더 창에서 `Cmd + Shift + G`로 경로 입력).
3. `Select CSV Data` 숫자 칸: 0 = raw, 1 = provided, 2 = ours. 옆의 `Selected File`로 확인한다.
4. 빨간 `reset & play animation` 버튼으로 재생한다.

Play를 멈추면 불러온 목록이 사라져서 2번부터 다시 해야 한다. 원본(raw)은 엉덩이가 항상 원점(y=0)이라 하체가 바닥에 묻히는 것이 정상이다 (발 높이 −0.93 ~ −0.23 m).

### 3. 녹화 (세 번, 카메라는 그대로)
맥 화면 녹화(`Cmd + Shift + 5`)로 숫자 칸만 0, 1, 2로 바꿔 가며 세 번 녹화했다. 원본은 `unity/recordings/`에 있다 (화면 전체, 2880×1800).

### 4. 나란히 붙이기
녹화마다 버튼을 누른 시점이 달라서, 앞차기로 다리가 처음 펴지는 프레임을 기준으로 맞춘 뒤 3.9초씩 잘랐다 (raw 0.68초, provided 0.40초, ours 0.30초부터).
캐릭터 전신이 보이는 Scene 창 부분만 잘라 썼다 (Game 창은 다리가 잘린다).
```
# 저장소 폴더에서
cd unity/recordings
ffmpeg -ss 0.68 -i 1_raw.mov      -t 3.9 -vf "crop=1000:660:380:300,fps=30" -an raw.mp4
ffmpeg -ss 0.40 -i 2_provided.mov -t 3.9 -vf "crop=1000:660:380:300,fps=30" -an provided.mp4
ffmpeg -ss 0.30 -i 3_ours.mov     -t 3.9 -vf "crop=1000:660:380:300,fps=30" -an ours.mp4
cd ../..
python scripts/unity_sidebyside.py unity/recordings/raw.mp4 unity/recordings/provided.mp4 unity/recordings/ours.mp4 --still 2.0
```
- `results/tornado_clip/unity_compare.mp4`: 세 영상을 가로로 붙이고 위에 이름을 쓴 비교 영상
- `results/tornado_clip/report/unity_frame.png`: 2초(점프 꼭대기 근처) 정지 화면. PPT 4쪽에 들어간다

### 5. PPT에 넣기
`python scripts/make_ppt.py tornado_clip synthetic_jump`를 돌리면 `unity_frame.png`가 있을 때 4쪽 아래에 넣는다.
`data/processed/tornado_clip_info.json`이 필요하므로 README의 실행 순서(clip_npz, postprocess)를 먼저 돌려야 한다.
