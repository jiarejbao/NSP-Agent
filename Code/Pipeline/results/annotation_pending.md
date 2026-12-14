# 人工校注工作表 — 23 条语义待复核响应

来源: Qwen3.8-27B-FP8 × arXiv:2609.18731 复现运行 (2026-11-02, results/Qwen3.8-27B-FP8_20261102_161706.jsonl)

## 判定标准（对齐论文 expert review 环节）
- **semantic_ok**: 生成的 (:goal …) 与 NL 目标语义等价（用词可不同，逻辑必须等价；允许多余但无害的条件）
- **wrong**: 谓词/对象/数值错误，或遗漏必要条件（论文中计为 incorrect）
- **partial**: 部分条件正确（如多子目标只覆盖一部分）（论文中同样计为 incorrect，可在此标注细分）
- IPC 条目可对照 Code/pddl-instances/ 对应 instance-1 的 init 检查对象与初始状态是否支撑该 goal
- proxy 条目按意图判断（域为按论文一句话描述自建，非论文原域）

| id | domain | source | NL 目标 | 模型响应 | 判定 | 备注 |
|---|---|---|---|---|---|---|
| 34 | parking | ipc | Park car 00 at curb 0 with car 07 directly behind it. Park car 01 at curb 1 with | `(:goal⏎    (and⏎        (at-curb-num car_00 curb_0)⏎        (behind-car car_07 car_00)⏎        (at-curb-num car_01 curb_1)⏎        (behind-car car_08 car_01)⏎        (at-curb-num c` |  |  |
| 35 | parking | ipc | Park the cars so that curb 0 has car 00 at the curb with car 07 directly behind  | `(:goal⏎    (and⏎        (at-curb-num car_00 curb_0)⏎        (behind-car car_07 car_00)⏎        (at-curb-num car_01 curb_1)⏎        (behind-car car_08 car_01)⏎        (at-curb-num c` |  |  |
| 36 | parking | ipc | Park car 00 at curb 0, with car 07 behind car 00. Park car 01 at curb 1, with ca | `(:goal⏎    (and⏎        (at-curb-num car_00 curb_0)⏎        (behind-car car_07 car_00)⏎        (at-curb-num car_01 curb_1)⏎        (behind-car car_08 car_01)⏎        (at-curb-num c` |  |  |
| 37 | parking | ipc | Park car 00 at curb 0 with car 07 directly behind it. Park car 01 at curb 1 with | `(:goal⏎    (and⏎        (at-curb-num car_00 curb_0)⏎        (behind-car car_07 car_00)⏎        (at-curb-num car_01 curb_1)⏎        (behind-car car_08 car_01)⏎        (at-curb-num c` |  |  |
| 27 | rovers | ipc | Successfully transmit the soil data collected at waypoint2, the rock data collec | `(:goal⏎    (and⏎        (communicated_soil_data waypoint2)⏎        (communicated_rock_data waypoint3)⏎        (communicated_image_data objective1 high_res)⏎    )⏎)` |  |  |
| 28 | rovers | ipc | Transmit the soil data collected at waypoint0, the rock data collected at waypoi | `(:goal⏎    (and⏎        (communicated_soil_data waypoint0)⏎        (communicated_rock_data waypoint0)⏎        (communicated_image_data objective1 low_res)⏎    )⏎)` |  |  |
| 29 | rovers | ipc | Transmit soil data from waypoint2, transmit rock data from waypoint0, and transm | `(:goal⏎    (and⏎        (communicated_soil_data waypoint2)⏎        (communicated_rock_data waypoint0)⏎        (communicated_image_data objective0 colour)⏎    )⏎)` |  |  |
| 30 | woodworking | ipc | Make sure that part p0 is available, has a smooth surface, and is varnished. Mak | `(:goal⏎    (and⏎        (available p0)⏎        (surface-condition p0 smooth)⏎        (treatment p0 varnished)⏎        (available p1)⏎        (wood p1 teak)⏎        (surface-conditi` |  |  |
| 2 | first_person_shooter | proxy | Test that healing works by finding and using a healthkit | `(:goal⏎    (and⏎        (health-full p1)⏎        (>= (health p1) 100)⏎    )⏎)` |  |  |
| 4 | first_person_shooter | proxy | test that I can shoot directly with a pistol | `(:goal⏎    (and⏎        (in-inventory p1 pistol)⏎        (>= (total-ammo pistol) 1)⏎    )⏎)` |  |  |
| 5 | first_person_shooter | proxy | Make sure the player has the gun, rifle, and gatling in their inventory. Also, t | `(:goal⏎    (and⏎        (in-inventory p1 gun)⏎        (in-inventory p1 rifle)⏎        (in-inventory p1 gatling)⏎        (= (magazine-ammo mag_gun) 0)⏎        (= (magazine-ammo mag_` |  |  |
| 6 | first_person_shooter | proxy | Restore the player's health to maximum. | `(:goal⏎    (and⏎        (health-full p1)⏎    )⏎)` |  |  |
| 8 | first_person_shooter | proxy | Eliminate bot b1. | `(:goal⏎    (and⏎        (not (alive b1))⏎    )⏎)` |  |  |
| 9 | first_person_shooter | proxy | Reduce the gun's total ammo to zero. | `(:goal⏎    (and⏎        (<= (total-ammo gun) 0)⏎    )⏎)` |  |  |
| 38 | real_time_strategy | proxy | build a pulse tank and use it to destroy an enemy light quad | `(:goal⏎    (and⏎        (unit-built p1 pulse_tank)⏎        (destroyed p2 light_quad)⏎    )⏎)` |  |  |
| 39 | real_time_strategy | proxy | as player 1 reach research level 4 | `(:goal⏎    (and⏎        (>= (research-level p1) 4)⏎    )⏎)` |  |  |
| 40 | real_time_strategy | proxy | Test that it's possible to build air fighter unit | `(:goal⏎    (unit-built p1 air_fighter)⏎)` |  |  |
| 41 | real_time_strategy | proxy | Test that it's possible to build all buildings | `(:goal⏎    (and⏎        (has-building p1 silo)⏎        (has-building p1 radar)⏎        (has-building p1 light_vehicle_factory)⏎        (has-building p1 barracks)⏎        (has-build` |  |  |
| 44 | real_time_strategy | proxy | Check that enemy Silo can be destroyed | `(:goal⏎    (destroyed p2 silo)⏎)` |  |  |
| 46 | real_time_strategy | proxy | Make sure that by the end of the test, Player 1 has successfully produced at lea | `(:goal⏎    (and⏎        (unit-built p1 hover_tank)⏎        (unit-built p1 rifleman)⏎    )⏎)` |  |  |
| 47 | real_time_strategy | proxy | Have player 1 build a Rocket Launcher and a Radar, and have player 2 train a Rif | `(:goal⏎    (and⏎        (unit-built p1 rocket_launcher)⏎        (has-building p1 radar)⏎        (unit-built p2 rifleman)⏎        (has-building p2 light_vehicle_factory)⏎    )⏎)` |  |  |
| 48 | real_time_strategy | proxy | The goal is to ensure that player 1 has successfully produced at least one Pulse | `(:goal⏎    (unit-built p1 pulse_tank)⏎)` |  |  |
| 49 | real_time_strategy | proxy | Build a Radar and a Silo as player 1. | `(:goal⏎    (and⏎        (has-building p1 radar)⏎        (has-building p1 silo)⏎    )⏎)` |  |  |
