# ����԰����ϵͳ �� 1 �ŵڶ��ν���

Flask ����װ档�ṩС��ͼ��һ��ʡʱ·�ߣ�������վ��ϸ��ͣ�˾����Լ��޽���ʾ���ӿڼ����������� [接口说明.md](接口说明.md) �� `examples/`��

## Windows ����

��ѹ���ں��� `app.py` ��Ŀ¼�� PowerShell����Ҫ Python 3.10 �����ϰ汾��

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

�������ʹ�� `py` ���� Python���ѵ�һ�е� `python` ���� `py`����������ͬһ̨��������һ�� PowerShell��

```powershell
Invoke-RestMethod http://127.0.0.1:5000/api/v1/map
Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:5000/api/v1/route-recommendations' -ContentType 'application/json' -InFile .\examples\01_two_required.request.json | ConvertTo-Json -Depth 9
```

������֤��`.\.venv\Scripts\python.exe verify.py`������֤ҵ���߼�ʱ�ɼ� `--service-only`����ģʽֻ��Ҫ Python ��׼�⡣

## ��ͼ��ǰ�˶�ȡ��ʽ

5��6 �Ŵ� **GET /api/v1/map** ��ͬһ�ݵ�ͼ��ʹ�� `nodes` �� `nodeId`��`x/y`��`ipId` ������չʾ��ʩ��`edges` ��������ͼ�����Ƽ���� `stops[].attractionId` ��Ӧ��ͼ `nodeId` ���վ���װ��վ���ÿ�β��з��ӡ���ǰ�� `index.html` �ŵ� `frontend/`��CSS/JS ���� `/static/�ļ���`��ҳ��ͨ��ͬԴ�����·������ API��

## ��ʽ��������

- **4 ��**����ǰ `data/demo_*.json` ����PAI ���ֽ���.pdf���������ʩ������·�κ���ͨ���Ŷӱ�����������͸���ʱ��Ϊ������ʾ�����õ�ʵ�� `mini_map.json` �� `mini_normal_day.json` �����������·�����������ʱ���ص�ͼ����Ӫ����ÿ���Ƽ��������¼��ء������ֶμ�֧�ָ�ʽ�� 接口说明.md��
- **2 ��**����ǰ����ҳ����ʾ `reference_search`����ʾ��С��ͼ�ο��������յ� 2 ��ģ���дһ��ͬĿ¼�� `team_adapter.py`������ `recommend_shortest(park_map, operations, request)`�����ڲ����� 2 �ŵ�ʵ����ڣ����ذ�����˳�����е���ʩ ID �б����� `attractionIds` ���ֵ䣩��û��·��ʱ���� Python �� `None`�����붨��� 接口说明.md������ģ����������ҳ����ʾ `team_module`��
- ����ǰ����ʽ���� JSON ����ʽģ�������ӣ��˶Է��ص���ʩ˳����վʱ��;��档

```powershell
$env:PARK_MAP_FILE = '.\data\mini_map.json'
$env:PARK_OPERATIONS_FILE = '.\data\mini_normal_day.json'
$env:PARK_PLANNER_MODULE = 'team_adapter'
.\.venv\Scripts\python.exe app.py
```
