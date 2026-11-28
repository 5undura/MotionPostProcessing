# 진행 상황 (모션 데이터 후처리 과제)

마지막 갱신: 2026-11-28. 시행착오의 자세한 기록은 `docs/devlog.md`, 요구사항 정리는 `docs/course_requirements.md`.

## 제출물 (마감 2026-11-30)
| 제출물 | 상태 | 위치 |
|---|---|---|
| 수정한 Python 코드 | 완료 | `scripts/postprocess.py` (+ 평가·그림 스크립트) |
| 전·후 비교 시각화 | 완료 | PPT 그림, `results/tornado_clip/compare.mp4`, `results/tornado_clip/report/` |
| PPT 보고서 (최대 4장) | 완료 | `report/Assignment_3D_motiondata.pptx` |
| GitHub | 완료 | main 브랜치 |
| (보너스) 추가 후처리 | 완료 | 7단계, 단계별 실험 `results/tornado_clip/ablation.md` |
| (보너스) Unity 캐릭터 영상 | 완료 | `results/tornado_clip/unity_compare.mp4`, PPT 4쪽 |

## 한 것
1. 제공 코드를 분석하고 문제를 정리했다 (`docs/project_notes.md`).
2. 후처리 7단계를 만들었다: 보간, 튀는 값 제거, 떨림 제거, 뼈 길이 고정, 기울기 보정, 디딘 발 고정, 접촉 기반 높이 복원.
3. 정답을 아는 가짜 데이터로 검증했다 (공중 엉덩이 오차 15.5 → 0.7cm, 점프 19/25cm, 정답 20/26cm).
4. 한 단계씩 켜는 실험(A0~A8)을 하고 논문 정의 지표(WHAM, GMD)로도 확인했다.
5. 기존 mocap 프로그램(RGB MoCap, FreeMoCap, Pose2Sim, WHAM, GVHMR 등)을 조사해 빠진 단계 2개(튀는 값 제거, 발 고정)를 추가했다.
6. One Euro 필터 비교, 포물선 맞추기, 키 보정, MediaPipe 내부 스무딩 끄기 옵션을 시도했다. 기본 설정에는 넣지 않았다.
7. 실제 영상은 회오리 발차기 유튜브 튜토리얼의 115~150초 구간(점프 4번)을 썼다.
   - 실제 영상에서 접촉 판정이 깨져서 '발이 멈춰 있으면 닿음' 방식으로 고쳤다.
   - 이 동작은 이륙 시점이 모호해서 물리식으로 높이를 검증할 수 없었다.
8. PPT 4장: 실제 영상(필수 비교)과 가짜 데이터(검증).
9. Unity에서 원본 / 제공 코드 / 내 결과를 캐릭터로 나란히 녹화했다 (2026-11-28).

## 하지 못한 것
- 가짜 데이터 시드를 여러 개로 바꿔 평균과 편차를 내는 것. 지금 숫자는 시드 하나의 결과다.
- 앞차기, 돌려차기 영상에 적용하는 것. 회오리 발차기 한 클립만 했다.

## 다시 만드는 방법
README의 실행 절과 같다.
```bash
cd scripts
python clip_npz.py tornado_dJcLrZRc1Bc 115 150 --out tornado_clip && python synthetic.py
python postprocess.py --only tornado_clip --ground-window 3 && python postprocess.py --only synthetic_jump
python evaluate.py
python ablation.py tornado_clip --ground-window 3 && python ablation.py synthetic_jump
python report_figs.py tornado_clip && python report_figs.py synthetic_jump
python make_ppt.py tornado_clip synthetic_jump
```
