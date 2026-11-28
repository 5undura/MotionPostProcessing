# 진행 상황과 앞으로의 계획 (모션 데이터 후처리 과제)

마지막 갱신: 2026-11-26. 시행착오의 자세한 기록은 `docs/devlog.md`, 요구사항 원문 정리는 `docs/course_requirements.md`.

## 제출 체크리스트 (마감: 과제 공지 후 2주 = 이번 주)
| 제출물 | 상태 | 위치 |
|---|---|---|
| 수정한 Python 코드 | ✅ | `scripts/postprocess.py` (+ 평가·그림 스크립트) |
| 전·후 비교 시각화 | ✅ | PPT 그림, `results/tornado_clip/compare.mp4`, `results/tornado_clip/report/` |
| PPT 보고서 (최대 4장) | ✅ 이름·학번만 넣으면 됨 | `report/Assignment_3D_motiondata.pptx` |
| GitHub 링크 | 🔄 작업 브랜치 → main 합치는 PR | |
| (보너스) Unity 캐릭터 영상 | ✅ | `results/tornado_clip/unity_compare.mp4`, 정지 화면 `report/unity_frame.png`, PPT 4쪽 |

## 지금까지 한 것 (요약)
1. 제공 코드 분석 → 문제 P1~P9 정리 (`docs/project_notes.md`)
2. 후처리 파이프라인 7단계: 보간 → 튀는 값 제거 → 떨림 제거 → 뼈 길이 고정 → 기울기 보정 → 디딘 발 고정 → 접촉 기반 높이 복원
3. 정답을 아는 가짜 데이터로 검증 (공중 엉덩이 오차 15.5 → 0.7cm, 점프 19/25cm vs 정답 20/26cm)
4. 한 단계씩 켜는 실험 (A0~A8) + 논문 정의 지표 (WHAM, GMD)
5. 기존 mocap 프로그램 조사 (RGB MoCap, FreeMoCap, Pose2Sim, WHAM, GVHMR 등) → 빠진 단계 2개 추가
6. R&D 후보 실행: One Euro 필터 비교, 포물선 맞추기, 키 보정, MediaPipe 내부 스무딩 끄기 옵션
7. 실제 영상: 회오리 발차기 유튜브 튜토리얼 115~150초 (점프 4번)
   - 실제 영상에서 접촉 판정이 깨짐 → '발이 멈춰 있으면 닿음' 방식으로 고침
   - 물리식 검증은 이 동작에서 불가능하다는 것 확인 (이륙 시점이 모호함)
8. PPT 4장: 실제 영상(필수 비교) + 가짜 데이터(검증)

## 남은 것 / 앞으로
- [ ] PPT 표지 이름·학번 → 제출
- [ ] main에 합치기 (PR) → 제출 링크는 main 기준
- [x] (보너스) Unity: 제공 코드 결과와 내 결과를 캐릭터로 나란히 녹화 (2026-11-28, Scene 뷰 녹화 → 앞차기 시점으로 맞춰 3.9초씩 자름)
- [ ] (선택) 가짜 데이터 시드 3개 평균±편차 (13주차 우수 보고서 기준)
- [ ] (선택) 회오리 발차기 외에 앞차기·돌려차기 영상에도 적용 → 파이널 프로젝트 입력으로 연결

## 다시 만드는 방법
```bash
cd scripts
python postprocess.py --only tornado_clip --ground-window 3 && python postprocess.py --only synthetic_jump
python evaluate.py
python ablation.py tornado_clip --ground-window 3 && python ablation.py synthetic_jump
python report_figs.py tornado_clip && python report_figs.py synthetic_jump
python make_ppt.py tornado_clip synthetic_jump
```
