"""Proper nouns: every line whose English has a term must use the Chinese name the game shows.  python -X utf8 tools/check_terms.py"""
import csv
import json
import os
import re

os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
G = {r'chronosphere': '超时空传', r'chrono.?legion': '超时空军团兵', r'chrono.?miner': '采矿车|矿场', r'time machine': '时间机器', r'time shift': '时空转移', r'timeline': '时间线',
     r'psychic sensor': '心灵探测器', r'psychic dominator': '心灵控制器', r'psychic beacon': '心灵信标', r'(psychic|psionic) amplifier': '心灵控制增幅器', r'psychic tower': '心灵控制塔',
     r'psychic cor|psy.?corps|psi.?corps': '超能力部队', r'weather (control|machine)': '天气控制机', r'lightning storm': '闪电风暴', r'iron curtain': '铁幕', r'nuclear missile|nuclear silo|missile silo': '核弹|导弹|发射井',
     r'nuclear reactor': '核子反应炉', r'tesla coil': '磁暴线圈', r'tesla (suit|troop)': '磁暴', r'tesla reactor': '磁能反应炉', r'tesla tank': '磁能坦克', r'prism tower': '光棱塔', r'prism tank': '光棱坦克',
     r'grand cannon': '巨炮', r'mirage': '幻影', r'gap generator': '裂缝产生器', r'spy satellite': '间谍卫星', r'magnetron': '磁电坦克', r'genetic mutator': '基因突变器', r'robot tank': '遥控坦克',
     r'battle lab': '作战实验室', r'cloning vat': '复制中心|克隆中心', r'grinder': '部队回收厂', r'bio.?reactor': '生化反应炉', r'force shield': '力场护盾', r'apocalypse': '天启坦克', r'kirov': '基洛夫',
     r'dreadnought': '无畏级战舰', r'boomer': '雷鸣潜艇', r'squid': '乌贼', r'dolphin': '海豚', r'\bseals?\b': '海豹', r'rocketeer': '火箭飞行兵', r'\bbrutes?\b': '狂兽人', r'terror drone': '恐怖机器人',
     r'crazy ivan': '疯狂伊文', r'desolator': '辐射工兵', r'conscript': '动员兵', r'guardian gi': '重装大兵', r'rhino': '犀牛', r'grizzly': '灰熊', r'\bmcv\b': '基地车', r'floating disc|\bdiscs?\b': '飞碟', r'lasher': '狂风坦克',
     r'gattling tank': '盖特机炮坦克', r'gattling cannon': '盖特机炮', r'initiate': '新兵', r'aegis': '宙斯盾', r'destroyer': '驱逐舰', r'typhoon': '台风级', r'yuri prime': '尤里X|尤里.?X', r'battle fortress': '战斗要塞',
     r'slave miner': '奴隶矿', r'war miner': '武装采矿车', r'mastermind': '精神控制车', r'chaos drone': '混乱', r'siege chopper': '武装直升机|攻城', r'\bboris\b': '鲍里斯', r'\bvirus\b': '病毒', r'harrier|intruder': '入侵者',
     r'black eagle': '黑鹰', r'night ?hawk': '夜鹰', r'spy plane': '侦察机', r'tank bunker': '坦克碉堡', r'battle bunker': '战斗碉堡', r'industrial plant': '工业工厂', r'ore purifier': '矿石精炼器', r'tank destroyer': '坦克杀手',
     r'attack dog': '警犬', r'tanya|tonya': '谭雅', r'carville': '卡维利', r'dugan': '杜根', r'romanov': '洛马诺夫', r'vladimir': '弗拉基米尔', r'einstein': '爱因斯坦', r'\beva\b': '伊娃|EVA', r'alcatraz': '恶魔岛',
     r'\bbing\b': '宾', r'fort bradley': '布雷德利堡', r'v-?3\b': 'V3|V三', r'demolition truck': '自爆卡车', r'flak trooper': '防空步兵', r'flak track': '防空履带车', r'flak cannon': '防空炮', r'sea scorpion': '海蝎',
     r'hornet': '黄蜂', r'osprey': '鱼鹰', r'sniper': '狙击手', r'terrorist': '恐怖分子', r'patriot missile': '爱国者', r'sentry gun': '哨戒炮', r'pillbox': '机枪碉堡', r'hind\b': '雌鹿', r'sub pen|naval yard': '船坞', r'shipyard': '造船厂|船坞'}


def lines():
    for r in json.load(open('work/movies/lines.json', encoding='utf-8')):
        yield f"{r['game']} {r['movie']} {r['key']}", r['en'], r['zh']
    for r in csv.DictReader(open('lines/voice.csv', encoding='utf-8-sig')):
        if r['zh']:
            yield r['name'], r['en'], r['zh']


if __name__ == '__main__':
    names = ''.join(r['text'] for r in csv.DictReader(open('lines/text/final.csv', encoding='utf-8-sig')) if r['key'].upper().startswith('NAME'))
    print('not a name in the game text:', [z for z in G.values() if not any(x in names for x in z.split('|'))])
    n = 0
    for a, en, zh in lines():
        for p, z in G.items():
            if re.search(p, en, re.I) and not re.search(z, zh, re.I):
                n += 1
                print(f'[{z}]', a, '|', en[:170], '|', zh)
    print(n, 'to look at')
