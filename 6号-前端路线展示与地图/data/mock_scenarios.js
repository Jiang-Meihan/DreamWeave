/**
 * 100% 真实联调样例：由仓库内 2 号 parkroute.service.solve() 对 4 号正式 JSON 实算生成，
 * 并直接收录 1 号 examples/01、04、06 原样响应。
 */
window.MOCK_SCENARIOS = {
  "real_cross_slot_3strategies": {
    "label": "阶段 3 · 跨午高峰三策略全区分（2 号实算 / 普通日 11:35）",
    "mapKey": "park_map",
    "scenarioLabel": "普通日（4 号 normal_day.json · 2 号实算）",
    "httpStatus": 200,
    "requestPayload": {
      "startNodeId": "entrance_main",
      "entryTime": "2026-12-05T11:35:00+08:00",
      "preferredIpIds": [
        "space",
        "prehistoric"
      ],
      "selectedAttractionIds": [
        "phantom_opera"
      ],
      "mustPlayIds": [
        "roller_coaster",
        "space_ride"
      ],
      "timeBudgetMinutes": 140
    },
    "apiResponse": {
      "waitTimesUpdatedAt": "2026-12-05T09:55:00+08:00",
      "waitTimesSimulated": true,
      "routes": [
        {
          "strategy": "SHORTEST_TIME",
          "attractionIds": [
            "roller_coaster",
            "space_ride"
          ],
          "totalMinutes": 85,
          "stops": [
            {
              "stopOrder": 1,
              "attractionId": "roller_coaster",
              "arrivalTime": "2026-12-05T11:45:00+08:00",
              "walkMinutes": 10,
              "waitMinutes": 25,
              "rideMinutes": 3,
              "departureTime": "2026-12-05T12:13:00+08:00"
            },
            {
              "stopOrder": 2,
              "attractionId": "space_ride",
              "arrivalTime": "2026-12-05T12:17:00+08:00",
              "walkMinutes": 4,
              "waitMinutes": 35,
              "rideMinutes": 8,
              "departureTime": "2026-12-05T13:00:00+08:00"
            }
          ]
        },
        {
          "strategy": "LOWEST_CROWD",
          "attractionIds": [
            "space_ride",
            "roller_coaster"
          ],
          "totalMinutes": 91,
          "stops": [
            {
              "stopOrder": 1,
              "attractionId": "space_ride",
              "arrivalTime": "2026-12-05T11:46:00+08:00",
              "walkMinutes": 11,
              "waitMinutes": 15,
              "rideMinutes": 8,
              "departureTime": "2026-12-05T12:09:00+08:00"
            },
            {
              "stopOrder": 2,
              "attractionId": "roller_coaster",
              "arrivalTime": "2026-12-05T12:13:00+08:00",
              "walkMinutes": 4,
              "waitMinutes": 50,
              "rideMinutes": 3,
              "departureTime": "2026-12-05T13:06:00+08:00"
            }
          ]
        },
        {
          "strategy": "MOST_ATTRACTIONS",
          "attractionIds": [
            "roller_coaster",
            "space_ride",
            "prehistoric_awakening"
          ],
          "totalMinutes": 124,
          "stops": [
            {
              "stopOrder": 1,
              "attractionId": "roller_coaster",
              "arrivalTime": "2026-12-05T11:45:00+08:00",
              "walkMinutes": 10,
              "waitMinutes": 25,
              "rideMinutes": 3,
              "departureTime": "2026-12-05T12:13:00+08:00"
            },
            {
              "stopOrder": 2,
              "attractionId": "space_ride",
              "arrivalTime": "2026-12-05T12:17:00+08:00",
              "walkMinutes": 4,
              "waitMinutes": 35,
              "rideMinutes": 8,
              "departureTime": "2026-12-05T13:00:00+08:00"
            },
            {
              "stopOrder": 3,
              "attractionId": "prehistoric_awakening",
              "arrivalTime": "2026-12-05T13:02:00+08:00",
              "walkMinutes": 2,
              "waitMinutes": 25,
              "rideMinutes": 12,
              "departureTime": "2026-12-05T13:39:00+08:00"
            }
          ]
        }
      ],
      "warnings": []
    }
  },
  "real_tc01_normal_full": {
    "label": "TC-01 · 普通日全图 10:00（2 号实算 / 多玩 4 项）",
    "mapKey": "park_map",
    "scenarioLabel": "普通日（4 号 normal_day.json · 2 号实算）",
    "httpStatus": 200,
    "requestPayload": {
      "startNodeId": "entrance_main",
      "entryTime": "2026-12-05T10:00:00+08:00",
      "preferredIpIds": [
        "space",
        "prehistoric"
      ],
      "selectedAttractionIds": [
        "phantom_opera"
      ],
      "mustPlayIds": [
        "roller_coaster",
        "space_ride"
      ],
      "timeBudgetMinutes": 120
    },
    "apiResponse": {
      "waitTimesUpdatedAt": "2026-12-05T09:55:00+08:00",
      "waitTimesSimulated": true,
      "routes": [
        {
          "strategy": "SHORTEST_TIME",
          "attractionIds": [
            "roller_coaster",
            "space_ride"
          ],
          "totalMinutes": 65,
          "stops": [
            {
              "stopOrder": 1,
              "attractionId": "roller_coaster",
              "arrivalTime": "2026-12-05T10:10:00+08:00",
              "walkMinutes": 10,
              "waitMinutes": 25,
              "rideMinutes": 3,
              "departureTime": "2026-12-05T10:38:00+08:00"
            },
            {
              "stopOrder": 2,
              "attractionId": "space_ride",
              "arrivalTime": "2026-12-05T10:42:00+08:00",
              "walkMinutes": 4,
              "waitMinutes": 15,
              "rideMinutes": 8,
              "departureTime": "2026-12-05T11:05:00+08:00"
            }
          ]
        },
        {
          "strategy": "LOWEST_CROWD",
          "attractionIds": [
            "roller_coaster",
            "space_ride"
          ],
          "totalMinutes": 65,
          "stops": [
            {
              "stopOrder": 1,
              "attractionId": "roller_coaster",
              "arrivalTime": "2026-12-05T10:10:00+08:00",
              "walkMinutes": 10,
              "waitMinutes": 25,
              "rideMinutes": 3,
              "departureTime": "2026-12-05T10:38:00+08:00"
            },
            {
              "stopOrder": 2,
              "attractionId": "space_ride",
              "arrivalTime": "2026-12-05T10:42:00+08:00",
              "walkMinutes": 4,
              "waitMinutes": 15,
              "rideMinutes": 8,
              "departureTime": "2026-12-05T11:05:00+08:00"
            }
          ]
        },
        {
          "strategy": "MOST_ATTRACTIONS",
          "attractionIds": [
            "phantom_opera",
            "prehistoric_awakening",
            "space_ride",
            "roller_coaster"
          ],
          "totalMinutes": 118,
          "stops": [
            {
              "stopOrder": 1,
              "attractionId": "phantom_opera",
              "arrivalTime": "2026-12-05T10:07:00+08:00",
              "walkMinutes": 7,
              "waitMinutes": 10,
              "rideMinutes": 20,
              "departureTime": "2026-12-05T10:37:00+08:00"
            },
            {
              "stopOrder": 2,
              "attractionId": "prehistoric_awakening",
              "arrivalTime": "2026-12-05T10:39:00+08:00",
              "walkMinutes": 2,
              "waitMinutes": 10,
              "rideMinutes": 12,
              "departureTime": "2026-12-05T11:01:00+08:00"
            },
            {
              "stopOrder": 3,
              "attractionId": "space_ride",
              "arrivalTime": "2026-12-05T11:03:00+08:00",
              "walkMinutes": 2,
              "waitMinutes": 15,
              "rideMinutes": 8,
              "departureTime": "2026-12-05T11:26:00+08:00"
            },
            {
              "stopOrder": 4,
              "attractionId": "roller_coaster",
              "arrivalTime": "2026-12-05T11:30:00+08:00",
              "walkMinutes": 4,
              "waitMinutes": 25,
              "rideMinutes": 3,
              "departureTime": "2026-12-05T11:58:00+08:00"
            }
          ]
        }
      ],
      "warnings": []
    }
  },
  "real_stage2_1hao_ex01": {
    "label": "阶段 2 首版 · 1 号小图示例 01（仅省时 67 分钟）",
    "mapKey": "mini_map",
    "scenarioLabel": "小地图普通日（1 号 examples/01）",
    "httpStatus": 200,
    "requestPayload": {
      "startNodeId": "entrance_main",
      "entryTime": "2026-12-05T10:00:00+08:00",
      "preferredIpIds": [],
      "selectedAttractionIds": [],
      "mustPlayIds": [
        "roller_coaster",
        "space_ride"
      ],
      "timeBudgetMinutes": 120
    },
    "apiResponse": {
      "waitTimesUpdatedAt": "2026-12-05T09:55:00+08:00",
      "waitTimesSimulated": true,
      "routes": [
        {
          "strategy": "SHORTEST_TIME",
          "attractionIds": [
            "roller_coaster",
            "space_ride"
          ],
          "stops": [
            {
              "stopOrder": 1,
              "attractionId": "roller_coaster",
              "arrivalTime": "2026-12-05T10:12:00+08:00",
              "departureTime": "2026-12-05T10:40:00+08:00",
              "walkMinutes": 12,
              "waitMinutes": 25,
              "rideMinutes": 3
            },
            {
              "stopOrder": 2,
              "attractionId": "space_ride",
              "arrivalTime": "2026-12-05T10:44:00+08:00",
              "departureTime": "2026-12-05T11:07:00+08:00",
              "walkMinutes": 4,
              "waitMinutes": 15,
              "rideMinutes": 8
            }
          ],
          "totalMinutes": 67
        }
      ],
      "warnings": []
    }
  },
  "real_tc04_peak_day": {
    "label": "TC-04 · 高峰日数据更新重算（65 分 → 100 分）",
    "mapKey": "park_map",
    "scenarioLabel": "高峰日（4 号 peak_day.json · 2 号实算）",
    "httpStatus": 200,
    "requestPayload": {
      "startNodeId": "entrance_main",
      "entryTime": "2026-12-05T10:00:00+08:00",
      "preferredIpIds": [
        "space",
        "prehistoric"
      ],
      "selectedAttractionIds": [
        "phantom_opera"
      ],
      "mustPlayIds": [
        "roller_coaster",
        "space_ride"
      ],
      "timeBudgetMinutes": 120
    },
    "apiResponse": {
      "waitTimesUpdatedAt": "2026-12-05T09:55:00+08:00",
      "waitTimesSimulated": true,
      "routes": [
        {
          "strategy": "SHORTEST_TIME",
          "attractionIds": [
            "roller_coaster",
            "space_ride"
          ],
          "totalMinutes": 100,
          "stops": [
            {
              "stopOrder": 1,
              "attractionId": "roller_coaster",
              "arrivalTime": "2026-12-05T10:10:00+08:00",
              "walkMinutes": 10,
              "waitMinutes": 45,
              "rideMinutes": 3,
              "departureTime": "2026-12-05T10:58:00+08:00"
            },
            {
              "stopOrder": 2,
              "attractionId": "space_ride",
              "arrivalTime": "2026-12-05T11:02:00+08:00",
              "walkMinutes": 4,
              "waitMinutes": 30,
              "rideMinutes": 8,
              "departureTime": "2026-12-05T11:40:00+08:00"
            }
          ]
        },
        {
          "strategy": "LOWEST_CROWD",
          "attractionIds": [
            "roller_coaster",
            "space_ride"
          ],
          "totalMinutes": 100,
          "stops": [
            {
              "stopOrder": 1,
              "attractionId": "roller_coaster",
              "arrivalTime": "2026-12-05T10:10:00+08:00",
              "walkMinutes": 10,
              "waitMinutes": 45,
              "rideMinutes": 3,
              "departureTime": "2026-12-05T10:58:00+08:00"
            },
            {
              "stopOrder": 2,
              "attractionId": "space_ride",
              "arrivalTime": "2026-12-05T11:02:00+08:00",
              "walkMinutes": 4,
              "waitMinutes": 30,
              "rideMinutes": 8,
              "departureTime": "2026-12-05T11:40:00+08:00"
            }
          ]
        },
        {
          "strategy": "MOST_ATTRACTIONS",
          "attractionIds": [
            "roller_coaster",
            "space_ride"
          ],
          "totalMinutes": 100,
          "stops": [
            {
              "stopOrder": 1,
              "attractionId": "roller_coaster",
              "arrivalTime": "2026-12-05T10:10:00+08:00",
              "walkMinutes": 10,
              "waitMinutes": 45,
              "rideMinutes": 3,
              "departureTime": "2026-12-05T10:58:00+08:00"
            },
            {
              "stopOrder": 2,
              "attractionId": "space_ride",
              "arrivalTime": "2026-12-05T11:02:00+08:00",
              "walkMinutes": 4,
              "waitMinutes": 30,
              "rideMinutes": 8,
              "departureTime": "2026-12-05T11:40:00+08:00"
            }
          ]
        }
      ],
      "warnings": []
    }
  },
  "real_tc03_must_play_closed": {
    "label": "TC-03 · 必玩设施停运无解（4 号 ride_closure.json）",
    "mapKey": "park_map",
    "scenarioLabel": "过山车全天停运（4 号 ride_closure.json）",
    "httpStatus": 200,
    "requestPayload": {
      "startNodeId": "entrance_main",
      "entryTime": "2026-12-05T10:00:00+08:00",
      "preferredIpIds": [
        "space",
        "prehistoric"
      ],
      "selectedAttractionIds": [
        "phantom_opera"
      ],
      "mustPlayIds": [
        "roller_coaster",
        "space_ride"
      ],
      "timeBudgetMinutes": 120
    },
    "apiResponse": {
      "waitTimesUpdatedAt": "2026-12-05T09:55:00+08:00",
      "waitTimesSimulated": true,
      "routes": [],
      "warnings": [
        {
          "code": "MUST_PLAY_CLOSED",
          "attractionId": "roller_coaster"
        },
        {
          "code": "NO_FEASIBLE_ROUTE"
        }
      ]
    }
  },
  "real_ex04_budget_no_route": {
    "label": "TC-02 · 预算不足无解（1 号 examples/04）",
    "mapKey": "mini_map",
    "scenarioLabel": "小地图预算 40 分钟（1 号 examples/04）",
    "httpStatus": 200,
    "requestPayload": {
      "startNodeId": "entrance_main",
      "entryTime": "2026-12-05T10:00:00+08:00",
      "preferredIpIds": [],
      "selectedAttractionIds": [
        "roller_coaster",
        "space_ride"
      ],
      "mustPlayIds": [],
      "timeBudgetMinutes": 40
    },
    "apiResponse": {
      "waitTimesUpdatedAt": "2026-12-05T09:55:00+08:00",
      "waitTimesSimulated": true,
      "routes": [],
      "warnings": [
        {
          "code": "NO_FEASIBLE_ROUTE"
        }
      ]
    }
  },
  "real_ex06_outside_hours": {
    "label": "异常兜底 · 超出营业时段 400（1 号 examples/06）",
    "mapKey": "mini_map",
    "scenarioLabel": "超出营业范围（1 号 examples/06）",
    "httpStatus": 400,
    "requestPayload": {
      "startNodeId": "entrance_main",
      "entryTime": "2026-12-05T19:30:00+08:00",
      "preferredIpIds": [],
      "selectedAttractionIds": [],
      "mustPlayIds": [
        "roller_coaster",
        "space_ride"
      ],
      "timeBudgetMinutes": 120
    },
    "apiResponse": {
      "error": {
        "code": "ENTRY_TIME_OUT_OF_RANGE",
        "message": "The requested visit is outside the supported time range."
      }
    }
  }
};
