/**
 * 离线兜底数据包：直接同步自仓库内 4 号正式 JSON、1 号联调小图与 9 号官方 UI 文案。
 * 当页面部署在 1 号 Flask 后端（同源 HTTP）时，优先通过 GET /api/v1/map 动态加载。
 */
window.PARK_MAPS = {
  "park_map": {
    "schemaVersion": "1.0",
    "graphType": "UNDIRECTED_WEIGHTED",
    "timeUnit": "minute",
    "coordinateSystem": "normalized_image_top_left",
    "simulated": true,
    "ipCategories": [
      {
        "ipId": "adventure",
        "nameEn": "Adventure",
        "nameZh": "冒险"
      },
      {
        "ipId": "space",
        "nameEn": "Space & Sci-Fi",
        "nameZh": "太空与科幻"
      },
      {
        "ipId": "prehistoric",
        "nameEn": "Prehistoric",
        "nameZh": "史前世界"
      },
      {
        "ipId": "horror",
        "nameEn": "Horror",
        "nameZh": "恐怖"
      },
      {
        "ipId": "performance",
        "nameEn": "Performance",
        "nameZh": "演出"
      },
      {
        "ipId": "family",
        "nameEn": "Family",
        "nameZh": "合家欢"
      },
      {
        "ipId": "fantasy",
        "nameEn": "Fantasy",
        "nameZh": "奇幻"
      }
    ],
    "nodes": [
      {
        "nodeId": "entrance_main",
        "nameEn": "Gateway of Dreams",
        "nameZh": "梦幻之门",
        "nodeType": "PUBLIC",
        "ipId": null,
        "rideDurationMinutes": 0,
        "x": 0.549167,
        "y": 0.882075,
        "zoneId": null
      },
      {
        "nodeId": "plaza_main",
        "nameEn": "Starlight Plaza",
        "nameZh": "星光广场",
        "nodeType": "PUBLIC",
        "ipId": null,
        "rideDurationMinutes": 0,
        "x": 0.549167,
        "y": 0.44717,
        "zoneId": "plaza"
      },
      {
        "nodeId": "junction_1",
        "nameEn": "J1",
        "nameZh": "主干道路口1",
        "nodeType": "JUNCTION",
        "ipId": null,
        "rideDurationMinutes": 0,
        "x": 0.549167,
        "y": 0.733962,
        "zoneId": null
      },
      {
        "nodeId": "junction_2",
        "nameEn": "J2",
        "nameZh": "主干道路口2",
        "nodeType": "JUNCTION",
        "ipId": null,
        "rideDurationMinutes": 0,
        "x": 0.549167,
        "y": 0.665094,
        "zoneId": null
      },
      {
        "nodeId": "junction_3",
        "nameEn": "J3",
        "nameZh": "主干道路口3",
        "nodeType": "JUNCTION",
        "ipId": null,
        "rideDurationMinutes": 0,
        "x": 0.549167,
        "y": 0.596226,
        "zoneId": null
      },
      {
        "nodeId": "junction_4",
        "nameEn": "J4",
        "nameZh": "冒险区路口",
        "nodeType": "JUNCTION",
        "ipId": null,
        "rideDurationMinutes": 0,
        "x": 0.326667,
        "y": 0.310377,
        "zoneId": null
      },
      {
        "nodeId": "raging_rapids",
        "nameEn": "Raging Rapids",
        "nameZh": "怒海狂潮",
        "nodeType": "ATTRACTION",
        "ipId": "adventure",
        "rideDurationMinutes": 8,
        "x": 0.215833,
        "y": 0.161321,
        "zoneId": "thrill"
      },
      {
        "nodeId": "skyfall",
        "nameEn": "Skyfall",
        "nameZh": "苍穹坠落",
        "nodeType": "ATTRACTION",
        "ipId": "adventure",
        "rideDurationMinutes": 3,
        "x": 0.125,
        "y": 0.390566,
        "zoneId": "thrill"
      },
      {
        "nodeId": "thunderstorm",
        "nameEn": "Thunderstorm",
        "nameZh": "雷霆风暴",
        "nodeType": "ATTRACTION",
        "ipId": "adventure",
        "rideDurationMinutes": 4,
        "x": 0.316667,
        "y": 0.44717,
        "zoneId": "thrill"
      },
      {
        "nodeId": "roller_coaster",
        "nameEn": "Velocity Rush",
        "nameZh": "极速狂飙",
        "nodeType": "ATTRACTION",
        "ipId": "adventure",
        "rideDurationMinutes": 3,
        "x": 0.488333,
        "y": 0.218868,
        "zoneId": "thrill"
      },
      {
        "nodeId": "space_ride",
        "nameEn": "Beyond Reality",
        "nameZh": "幻境穿梭",
        "nodeType": "ATTRACTION",
        "ipId": "space",
        "rideDurationMinutes": 8,
        "x": 0.8025,
        "y": 0.265094,
        "zoneId": "discovery"
      },
      {
        "nodeId": "prehistoric_awakening",
        "nameEn": "Prehistoric Awakening",
        "nameZh": "远古复苏",
        "nodeType": "ATTRACTION",
        "ipId": "prehistoric",
        "rideDurationMinutes": 12,
        "x": 0.8525,
        "y": 0.390566,
        "zoneId": "discovery"
      },
      {
        "nodeId": "parallel_universe",
        "nameEn": "Parallel Universe",
        "nameZh": "平行宇宙",
        "nodeType": "ATTRACTION",
        "ipId": "space",
        "rideDurationMinutes": 10,
        "x": 0.903333,
        "y": 0.516038,
        "zoneId": "discovery"
      },
      {
        "nodeId": "valley_of_shadows",
        "nameEn": "Valley of Shadows",
        "nameZh": "暗影幽谷",
        "nodeType": "ATTRACTION",
        "ipId": "horror",
        "rideDurationMinutes": 10,
        "x": 0.741667,
        "y": 0.665094,
        "zoneId": "theatre"
      },
      {
        "nodeId": "phantom_opera",
        "nameEn": "Phantom Opera House",
        "nameZh": "幻影歌剧院",
        "nodeType": "ATTRACTION",
        "ipId": "performance",
        "rideDurationMinutes": 20,
        "x": 0.630833,
        "y": 0.34434,
        "zoneId": "theatre"
      },
      {
        "nodeId": "sky_eye",
        "nameEn": "Sky Eye",
        "nameZh": "天际之眼",
        "nodeType": "ATTRACTION",
        "ipId": "family",
        "rideDurationMinutes": 12,
        "x": 0.3875,
        "y": 0.596226,
        "zoneId": "family"
      },
      {
        "nodeId": "castle_of_eternity",
        "nameEn": "Castle of Eternity",
        "nameZh": "永恒之城",
        "nodeType": "ATTRACTION",
        "ipId": "fantasy",
        "rideDurationMinutes": 15,
        "x": 0.3875,
        "y": 0.733962,
        "zoneId": "family"
      }
    ],
    "edges": [
      {
        "fromNodeId": "entrance_main",
        "toNodeId": "junction_1",
        "walkingMinutes": 2
      },
      {
        "fromNodeId": "junction_1",
        "toNodeId": "junction_2",
        "walkingMinutes": 1
      },
      {
        "fromNodeId": "junction_2",
        "toNodeId": "junction_3",
        "walkingMinutes": 1
      },
      {
        "fromNodeId": "junction_3",
        "toNodeId": "plaza_main",
        "walkingMinutes": 2
      },
      {
        "fromNodeId": "junction_1",
        "toNodeId": "castle_of_eternity",
        "walkingMinutes": 1
      },
      {
        "fromNodeId": "junction_2",
        "toNodeId": "valley_of_shadows",
        "walkingMinutes": 2
      },
      {
        "fromNodeId": "junction_3",
        "toNodeId": "sky_eye",
        "walkingMinutes": 1
      },
      {
        "fromNodeId": "plaza_main",
        "toNodeId": "junction_4",
        "walkingMinutes": 4
      },
      {
        "fromNodeId": "junction_4",
        "toNodeId": "raging_rapids",
        "walkingMinutes": 3
      },
      {
        "fromNodeId": "junction_4",
        "toNodeId": "skyfall",
        "walkingMinutes": 3
      },
      {
        "fromNodeId": "junction_4",
        "toNodeId": "thunderstorm",
        "walkingMinutes": 2
      },
      {
        "fromNodeId": "junction_4",
        "toNodeId": "roller_coaster",
        "walkingMinutes": 2
      },
      {
        "fromNodeId": "roller_coaster",
        "toNodeId": "space_ride",
        "walkingMinutes": 4
      },
      {
        "fromNodeId": "space_ride",
        "toNodeId": "prehistoric_awakening",
        "walkingMinutes": 2
      },
      {
        "fromNodeId": "prehistoric_awakening",
        "toNodeId": "parallel_universe",
        "walkingMinutes": 2
      },
      {
        "fromNodeId": "parallel_universe",
        "toNodeId": "valley_of_shadows",
        "walkingMinutes": 3
      },
      {
        "fromNodeId": "valley_of_shadows",
        "toNodeId": "plaza_main",
        "walkingMinutes": 3
      },
      {
        "fromNodeId": "prehistoric_awakening",
        "toNodeId": "plaza_main",
        "walkingMinutes": 4
      },
      {
        "fromNodeId": "phantom_opera",
        "toNodeId": "plaza_main",
        "walkingMinutes": 1
      },
      {
        "fromNodeId": "raging_rapids",
        "toNodeId": "skyfall",
        "walkingMinutes": 3
      },
      {
        "fromNodeId": "raging_rapids",
        "toNodeId": "roller_coaster",
        "walkingMinutes": 4
      },
      {
        "fromNodeId": "skyfall",
        "toNodeId": "thunderstorm",
        "walkingMinutes": 2
      },
      {
        "fromNodeId": "roller_coaster",
        "toNodeId": "phantom_opera",
        "walkingMinutes": 3
      },
      {
        "fromNodeId": "phantom_opera",
        "toNodeId": "prehistoric_awakening",
        "walkingMinutes": 2
      },
      {
        "fromNodeId": "thunderstorm",
        "toNodeId": "sky_eye",
        "walkingMinutes": 3
      },
      {
        "fromNodeId": "skyfall",
        "toNodeId": "castle_of_eternity",
        "walkingMinutes": 5
      },
      {
        "fromNodeId": "prehistoric_awakening",
        "toNodeId": "valley_of_shadows",
        "walkingMinutes": 4
      }
    ],
    "zones": [
      {
        "zoneId": "thrill",
        "nameZh": "惊险冒险区"
      },
      {
        "zoneId": "discovery",
        "nameZh": "时空探索区"
      },
      {
        "zoneId": "theatre",
        "nameZh": "沉浸剧场区"
      },
      {
        "zoneId": "family",
        "nameZh": "奇幻亲子区"
      },
      {
        "zoneId": "plaza",
        "nameZh": "公共演艺空间"
      }
    ]
  },
  "mini_map": {
    "schemaVersion": "1.0",
    "graphType": "UNDIRECTED_WEIGHTED",
    "timeUnit": "minute",
    "coordinateSystem": "normalized_image_top_left",
    "simulated": true,
    "ipCategories": [
      {
        "ipId": "adventure",
        "nameEn": "Adventure",
        "nameZh": "冒险"
      },
      {
        "ipId": "space",
        "nameEn": "Space & Sci-Fi",
        "nameZh": "太空与科幻"
      },
      {
        "ipId": "prehistoric",
        "nameEn": "Prehistoric",
        "nameZh": "史前世界"
      }
    ],
    "nodes": [
      {
        "nodeId": "entrance_main",
        "nameEn": "Gateway of Dreams",
        "nameZh": "梦幻之门",
        "nodeType": "PUBLIC",
        "ipId": null,
        "rideDurationMinutes": 0,
        "x": 0.549167,
        "y": 0.882075,
        "zoneId": null
      },
      {
        "nodeId": "plaza_main",
        "nameEn": "Starlight Plaza",
        "nameZh": "星光广场",
        "nodeType": "PUBLIC",
        "ipId": null,
        "rideDurationMinutes": 0,
        "x": 0.549167,
        "y": 0.44717,
        "zoneId": "plaza"
      },
      {
        "nodeId": "junction_1",
        "nameEn": "J1",
        "nameZh": "主干道路口1",
        "nodeType": "JUNCTION",
        "ipId": null,
        "rideDurationMinutes": 0,
        "x": 0.549167,
        "y": 0.733962,
        "zoneId": null
      },
      {
        "nodeId": "junction_2",
        "nameEn": "J2",
        "nameZh": "主干道路口2",
        "nodeType": "JUNCTION",
        "ipId": null,
        "rideDurationMinutes": 0,
        "x": 0.549167,
        "y": 0.665094,
        "zoneId": null
      },
      {
        "nodeId": "junction_3",
        "nameEn": "J3",
        "nameZh": "主干道路口3",
        "nodeType": "JUNCTION",
        "ipId": null,
        "rideDurationMinutes": 0,
        "x": 0.549167,
        "y": 0.596226,
        "zoneId": null
      },
      {
        "nodeId": "junction_4",
        "nameEn": "J4",
        "nameZh": "冒险区路口",
        "nodeType": "JUNCTION",
        "ipId": null,
        "rideDurationMinutes": 0,
        "x": 0.326667,
        "y": 0.310377,
        "zoneId": null
      },
      {
        "nodeId": "roller_coaster",
        "nameEn": "Velocity Rush",
        "nameZh": "极速狂飙",
        "nodeType": "ATTRACTION",
        "ipId": "adventure",
        "rideDurationMinutes": 3,
        "x": 0.488333,
        "y": 0.218868,
        "zoneId": "thrill"
      },
      {
        "nodeId": "space_ride",
        "nameEn": "Beyond Reality",
        "nameZh": "幻境穿梭",
        "nodeType": "ATTRACTION",
        "ipId": "space",
        "rideDurationMinutes": 8,
        "x": 0.8025,
        "y": 0.265094,
        "zoneId": "discovery"
      },
      {
        "nodeId": "prehistoric_awakening",
        "nameEn": "Prehistoric Awakening",
        "nameZh": "远古复苏",
        "nodeType": "ATTRACTION",
        "ipId": "prehistoric",
        "rideDurationMinutes": 12,
        "x": 0.8525,
        "y": 0.390566,
        "zoneId": "discovery"
      }
    ],
    "edges": [
      {
        "fromNodeId": "entrance_main",
        "toNodeId": "junction_1",
        "walkingMinutes": 2
      },
      {
        "fromNodeId": "junction_1",
        "toNodeId": "junction_2",
        "walkingMinutes": 1
      },
      {
        "fromNodeId": "junction_2",
        "toNodeId": "junction_3",
        "walkingMinutes": 1
      },
      {
        "fromNodeId": "junction_3",
        "toNodeId": "plaza_main",
        "walkingMinutes": 2
      },
      {
        "fromNodeId": "plaza_main",
        "toNodeId": "junction_4",
        "walkingMinutes": 4
      },
      {
        "fromNodeId": "junction_4",
        "toNodeId": "roller_coaster",
        "walkingMinutes": 2
      },
      {
        "fromNodeId": "roller_coaster",
        "toNodeId": "space_ride",
        "walkingMinutes": 4
      },
      {
        "fromNodeId": "space_ride",
        "toNodeId": "prehistoric_awakening",
        "walkingMinutes": 2
      },
      {
        "fromNodeId": "prehistoric_awakening",
        "toNodeId": "plaza_main",
        "walkingMinutes": 4
      }
    ],
    "zones": [
      {
        "zoneId": "thrill",
        "nameZh": "惊险冒险区"
      },
      {
        "zoneId": "discovery",
        "nameZh": "时空探索区"
      },
      {
        "zoneId": "theatre",
        "nameZh": "沉浸剧场区"
      },
      {
        "zoneId": "family",
        "nameZh": "奇幻亲子区"
      },
      {
        "zoneId": "plaza",
        "nameZh": "公共演艺空间"
      }
    ]
  },
  "demo_mini_map": {
    "graphType": "UNDIRECTED",
    "timeUnit": "minute",
    "ipCategories": [
      {
        "ipId": "adventure",
        "nameEn": "Adventure",
        "nameZh": "冒险"
      },
      {
        "ipId": "space",
        "nameEn": "Space",
        "nameZh": "太空"
      },
      {
        "ipId": "prehistoric",
        "nameEn": "Prehistoric",
        "nameZh": "史前"
      }
    ],
    "nodes": [
      {
        "nodeId": "entrance_main",
        "nameEn": "Gateway of Dreams",
        "nameZh": "梦想之门",
        "nodeType": "PUBLIC",
        "x": 0.09,
        "y": 0.31,
        "rideDurationMinutes": 0
      },
      {
        "nodeId": "plaza_main",
        "nameEn": "Starlight Plaza",
        "nameZh": "星光广场",
        "nodeType": "PUBLIC",
        "x": 0.38,
        "y": 0.64,
        "rideDurationMinutes": 0
      },
      {
        "nodeId": "junction_1",
        "nameEn": "J1",
        "nameZh": "J1",
        "nodeType": "JUNCTION",
        "x": 0.2,
        "y": 0.31,
        "rideDurationMinutes": 0
      },
      {
        "nodeId": "junction_2",
        "nameEn": "J2",
        "nameZh": "J2",
        "nodeType": "JUNCTION",
        "x": 0.29,
        "y": 0.39,
        "rideDurationMinutes": 0
      },
      {
        "nodeId": "junction_3",
        "nameEn": "J3",
        "nameZh": "J3",
        "nodeType": "JUNCTION",
        "x": 0.34,
        "y": 0.5,
        "rideDurationMinutes": 0
      },
      {
        "nodeId": "junction_4",
        "nameEn": "J4",
        "nameZh": "J4",
        "nodeType": "JUNCTION",
        "x": 0.57,
        "y": 0.5,
        "rideDurationMinutes": 0
      },
      {
        "nodeId": "roller_coaster",
        "nameEn": "Velocity Rush",
        "nameZh": "极速狂飙",
        "nodeType": "ATTRACTION",
        "ipId": "adventure",
        "rideDurationMinutes": 3,
        "x": 0.76,
        "y": 0.5
      },
      {
        "nodeId": "space_ride",
        "nameEn": "Beyond Reality",
        "nameZh": "超越现实",
        "nodeType": "ATTRACTION",
        "ipId": "space",
        "rideDurationMinutes": 8,
        "x": 0.79,
        "y": 0.75
      },
      {
        "nodeId": "prehistoric_awakening",
        "nameEn": "Prehistoric Awakening",
        "nameZh": "史前觉醒",
        "nodeType": "ATTRACTION",
        "ipId": "prehistoric",
        "rideDurationMinutes": 12,
        "x": 0.54,
        "y": 0.81
      }
    ],
    "edges": [
      {
        "fromNodeId": "entrance_main",
        "toNodeId": "junction_1",
        "walkingMinutes": 2
      },
      {
        "fromNodeId": "junction_1",
        "toNodeId": "junction_2",
        "walkingMinutes": 1
      },
      {
        "fromNodeId": "junction_2",
        "toNodeId": "junction_3",
        "walkingMinutes": 1
      },
      {
        "fromNodeId": "junction_3",
        "toNodeId": "plaza_main",
        "walkingMinutes": 2
      },
      {
        "fromNodeId": "plaza_main",
        "toNodeId": "junction_4",
        "walkingMinutes": 4
      },
      {
        "fromNodeId": "junction_4",
        "toNodeId": "roller_coaster",
        "walkingMinutes": 2
      },
      {
        "fromNodeId": "roller_coaster",
        "toNodeId": "space_ride",
        "walkingMinutes": 4
      },
      {
        "fromNodeId": "space_ride",
        "toNodeId": "prehistoric_awakening",
        "walkingMinutes": 2
      },
      {
        "fromNodeId": "prehistoric_awakening",
        "toNodeId": "plaza_main",
        "walkingMinutes": 4
      }
    ]
  }
};

window.PLAZA_SHOWS = {
  "timezone": "Asia/Kuala_Lumpur",
  "frequency": "DAILY",
  "shows": [
    {
      "showId": "starlight_welcome",
      "nameZh": "星光迎宾秀",
      "nameEn": "Starlight Welcome",
      "nodeId": "plaza_main",
      "startTime": "11:00",
      "endTime": "11:15"
    },
    {
      "showId": "time_parade",
      "nameZh": "时空巡游",
      "nameEn": "Parade Through Time",
      "nodeId": "plaza_main",
      "startTime": "15:30",
      "endTime": "15:50"
    },
    {
      "showId": "starlight_finale",
      "nameZh": "星光终章",
      "nameEn": "Starlight Finale",
      "nodeId": "plaza_main",
      "startTime": "19:15",
      "endTime": "19:40"
    }
  ]
};

window.MEMBER9_UI_CONTENT = {
  "sourceData": "Member4 Map and Operational Data v3.1 / park_map.json",
  "facilityDescriptions": {
    "roller_coaster": {
      "nameEn": "Velocity Rush",
      "ipId": "adventure",
      "description": "A thrilling roller coaster for visitors who enjoy fast rides."
    },
    "space_ride": {
      "nameEn": "Beyond Reality",
      "ipId": "space",
      "description": "A space-themed ride for fans of science fiction."
    },
    "prehistoric_awakening": {
      "nameEn": "Prehistoric Awakening",
      "ipId": "prehistoric",
      "description": "An attraction where visitors can explore the prehistoric world."
    },
    "valley_of_shadows": {
      "nameEn": "Valley of Shadows",
      "ipId": "horror",
      "description": "A horror-themed attraction with a mysterious atmosphere."
    },
    "sky_eye": {
      "nameEn": "Sky Eye",
      "ipId": "family",
      "description": "A Ferris wheel for families to enjoy views of the park."
    },
    "castle_of_eternity": {
      "nameEn": "Castle of Eternity",
      "ipId": "fantasy",
      "description": "A castle-themed attraction for visitors who enjoy fantasy."
    }
  },
  "uiMessages": {
    "ATTRACTION_CLOSED": "This attraction is closed at the expected arrival time and cannot be visited as a ride stop.",
    "MUST_PLAY_CLOSED": "This attraction is closed at the expected arrival time and cannot be visited as a ride stop.",
    "NO_FEASIBLE_ROUTE": "There is no route that meets your current requirements. Try to change your attraction selection or time budget.",
    "SIMULATED_DATA": "Route times, queue estimates and crowd levels use simulated data instead of real-time park information."
  }
};
