"""Điều kiện của kế hoạch 21 mốc và của bộ mẫu đối chứng QA-01, QA-03."""
import json
import tomllib

QA = ['NF-04','02','01','01/02','02','04','08','03','03/04','05','06','04',
      '01/07','05','07','04/07','07','04/07','01/07','07','05/06/07']
DUE = {0:'D01',1:'D02',2:'D03',3:'D04',5:'D05',7:'D06',8:'D07',9:'D08',10:'D09'}


def required(stage):
    i = int(stage['id'][1:])
    codes = set(['NF-04'] if not i else ['QA-'+v for v in QA[i].split('/')])
    for fr in stage['requirements']:
        n = int(fr[3:])
        for j,(a,b) in enumerate([(3,12),(13,16),(25,32),(17,24),(57,64),
                                   (65,72),(33,56),(73,80)],1):
            if a <= n <= b or j == 4 and 41 <= n <= 48:
                codes.add(f'QA-{j:02}')
    codes.add('NF-06')
    if i == 6:
        codes.update(f'NF-{j:02}' for j in range(1,8))
    if i in DUE:
        codes.add(DUE[i])
    if i >= 11:
        codes.add('D10-'+stage['id'])
    if i in (3,7):
        codes.add('benchmark')
    return sorted(codes | {'ci'})


def validate_plan(root, plan):
    owners = {x.split('|')[1].strip():x.split('|')[3].strip()
              for x in (root/'requirements.md').read_text().splitlines() if x.startswith('| FR-')}
    base = root.parents[1]
    agents = {p.stem:tomllib.loads(p.read_text()) for p in (base/'.codex/agents').glob('*.toml')}
    if len(agents)!=11 or any(k!=v['name'] for k,v in agents.items()):
        raise ValueError('Sai cấu hình agent')
    for role in ['tuvi-planner','tuvi-review']:
        if agents[role].get('sandbox_mode')!='read-only':
            raise ValueError('Thiếu giới hạn chỉ đọc')
    for s in plan:
        flow = (root/'flows'/(s['id']+'.md')).read_text()
        if (s['qa'] != [k for k in required(s) if k.startswith(('QA','NF'))]
                or not s['owners'] or any(a not in agents or a not in flow for a in s['owners'])
                or any(owners[k] not in s['owners'] for k in s['requirements'])):
            raise ValueError('Sai QA/NF hoặc phân công '+s['id'])


def benchmark(stage, rows):
    if not isinstance(rows,list) or not rows:
        raise ValueError('Thiếu mẫu')
    ids, inputs, tags, scores = set(),set(),set(),[]
    groups = {'grounded':0,'missing':0,'noise':0}
    for row in rows:
        if not isinstance(row,dict) or not all(isinstance(row.get(k),str) and row[k].strip()
                for k in ('id','source','version')) or not row['input']:
            raise ValueError('Thiếu nguồn hoặc dữ liệu')
        ids.add(row['id'])
        inputs.add(json.dumps(row['input'],sort_keys=True,ensure_ascii=False))
        if stage == 'S03':
            target = row['expected']
            if (not row['expert'] or not isinstance(target,dict) or not target.get('calendar')
                    or len(target['palaces'])!=12 or not all(target['palaces'])
                    or json.dumps(target,sort_keys=True)!=json.dumps(row['actual'],sort_keys=True)):
                raise ValueError('Sai dữ kiện hoặc thiếu chuyên gia')
            tags.update(row['tags'])
        else:
            groups[row['group']] += 1
            grades = row['grades']
            if (row['critical'] is not False or not row['answer'] or not row['rubric']
                    or not isinstance(grades,dict) or len(grades)!=2
                    or len({x.strip().casefold() for x in grades if x.strip()})!=2
                    or any(type(x)!=int or not 1<=x<=5 for x in grades.values())):
                raise ValueError('Sai đánh giá AI')
            scores.append(min(grades.values())>=4)
    if len(ids)!=len(rows) or len(inputs)!=len(rows):
        raise ValueError('Trùng mẫu')
    if stage=='S03':
        if len(rows)<200 or not {'hour','sex','cuc','midnight','tet','leap','period'}<=tags:
            raise ValueError('Thiếu độ phủ QA-01')
    elif any(groups[k]<n for k,n in zip(groups,(100,30,30))) or sum(scores)*10<len(rows)*9:
        raise ValueError('Thiếu độ phủ hoặc điểm QA-03')
