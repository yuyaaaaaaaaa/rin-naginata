#!/usr/bin/env python3
"""薙刀漢直の150字とかなを混ぜた読み（実けん など）から熟語を引く、Mozc 用の辞書を作る。

使い方: python3 build.py <Mozcの辞書のフォルダ> <漢直の配列.json（resources/kanchoku/naginata_kanchoku.json）> <書き出すファイル>

フォルダには google/mozc の次のファイルを置く。
  src/data/dictionary_oss/dictionary00.txt〜dictionary09.txt と id.def
  src/data/single_kanji/single_kanji.tsv
"""
import json,itertools,collections,sys,re
D=sys.argv[1].rstrip('/')+'/'
d=json.load(open(sys.argv[2]))
K={c for f in d['faces'] for c in f['keys'].values() if '\u4e00'<=c<='\u9fff'}
iskan=lambda c:'\u4e00'<=c<='\u9fff' or c=='々'
ids={}
for l in open(D+'id.def'):
    n,p=l.split(' ',1); ids[int(n)]=p.strip().split(',')
R=collections.defaultdict(set)
for l in open(D+'single_kanji.tsv'):
    r,ks=l.rstrip('\n').split('\t')[:2]
    for k in ks: R[k].add(r)
dak=str.maketrans('かきくけこさしすせそたちつてとはひふへほ','がぎぐげござじずぜぞだぢづでどばびぶべぼ')
han=str.maketrans('はひふへほ','ぱぴぷぺぽ')
def var(k):
    o=set(R[k])
    for r in list(o):
        o.add(r[0].translate(dak)+r[1:]); o.add(r[0].translate(han)+r[1:])
    for r in list(o):
        if len(r)>1 and r[-1] in 'つちくき': o.add(r[:-1]+'っ')
    return o
V={}
rows=[];surf=set()
for i in range(10):
    for l in open(D+f'dictionary0{i}.txt'):
        a=l.rstrip('\n').split('\t'); k,lid,rid,c,v=a[0],int(a[1]),int(a[2]),int(a[3]),a[4]
        if any(ch in K for ch in v): surf.add(v); rows.append((k,lid,rid,c,v,a[5] if len(a)>5 else ''))
def align(w,r):
    """語の各文字に読みを割り当てる。一意に決まらなければ最初の割り当て群をすべて返す"""
    res=[]
    def go(i,j,acc):
        if len(res)>4: return
        if i==len(w):
            if j==len(r): res.append(acc)
            return
        ch=w[i]
        if not iskan(ch):
            h=chr(ord(ch)-0x60) if 'ァ'<=ch<='ヶ' else ch
            if r[j:j+1]==h: go(i+1,j+1,acc+[h])
            return
        if ch=='々': vs=V.setdefault(w[i-1],var(w[i-1])) if i else ()
        else: vs=V.setdefault(ch,var(ch))
        for x in vs:
            if r.startswith(x,j): go(i+1,j+len(x),acc+[x])
    go(0,0,[])
    return res
# ふだんの文で「漢字＋かな」と続いたときに、助詞・活用・助動詞として読まれるもの
TAIL=set('はがをにへとでものやかねよなしただてばさみめけせれりるらろえ')|set('から まで です ます した して する ない なら には とは では でも とも にも へは へも への との での など だけ しか ほど より くらい ぐらい って たち さん くん ちゃん さま だった たい たら たり なの のは のが のを のに のも のか かも かな だが だと だろう でき できる いる ある こと もの とき そう よう ごろ ころ ずつ ごと さえ こそ すら いい よい なる なり ながら だし とか なく にて らしい らしく おき つき め じゅう ちゅう'.split())
ICH=set('見出来') ; AUX=set('そう よう たい た て ない ます られ させ れば ろ る'.split())
TAILG=dict(zip('うくすつぬむるぐぶ',['動詞ワ行五段','動詞カ行五段','動詞サ行五段','動詞タ行五段','動詞ナ行五段','動詞マ行五段','動詞ラ行五段','動詞ガ行五段','動詞バ行五段']))
def pos(l,r,v,c):
    """(ファイルに書く品詞 or None, 試算で使うか)"""
    p=ids[l]
    if l!=r: return None
    if p[0]=='名詞':
        q=p[1]
        if q=='サ変接続': return '名詞サ変'
        if q=='形容動詞語幹': return '名詞形動'
        if q in('一般','副詞可能','ナイ形容詞語幹','代名詞'): return '名詞'
        if q=='固有名詞' and p[2]=='地域' and c<=6500: return '地名'
        if q=='固有名詞' and p[2]=='人名' and p[3]=='姓' and c<=5500: return '姓'
        return None
    if p[0]=='副詞': return '名詞'
    if p[0]=='連体詞': return '名詞'
    if p[0] in('動詞','形容詞') and p[1]=='自立':
        if p[5]!='基本形': return '(活用)'
        cf=p[4]
        if p[0]=='形容詞': return '形容詞' if cf.startswith('形容詞') else '(活用)'
        if cf.startswith('五段'): return TAILG.get(v[-1],'(活用)')
        if cf.startswith('一段') : return '動詞一段'
        return '(活用)'
SURF=surf
ADJ={v[0] for k,l,r,c,v,x in rows if ids[l][0]=='形容詞' and len(v)==2 and v[1]=='い' and v[0] in K}|ICH
TAIL=TAIL-set('さみめけせれりるらろえ')
VI,VM=6600,6400
out={};IDR=collections.defaultdict(set);mixr=set()
SR=collections.defaultdict(set)
for k,l,r,c,v,x in rows:
    if not x and v[:2] not in('思さ','思し','思す','思せ','思そ'): SR[v].add(k)
NG=re.compile(r'[ぁ-ん]')
for k,l,r,c,v,x in rows:
    p=pos(l,r,v,c)
    if not p or x or not re.fullmatch(r'[\u4e00-\u9fff々ぁ-んー]+',v): continue
    verb=ids[l][0] in('動詞','形容詞')
    if verb and v[:2] in('思さ','思し','思す','思せ','思そ'): continue
    nk=sum(map(iskan,v)); idx=[i for i,ch in enumerate(v) if ch in K]
    # そのままの表記: 150字とかなだけで書ける語。漢字の直後の区切りを正しくするために入れる
    if all(ch in K or not iskan(ch) for ch in v) and c<=(VI if verb else 9000):
        t=(v,v,p,l); IDR[t].add(k); out[t]=min(c,out.get(t,99999))
    if c>(VM if verb else 7600) or nk<2 or not idx: continue
    if not verb:
        if nk>6 or re.search(r'[\u4e00-\u9fff々](の|な|や|と|が|を|に|は|も|で)[\u4e00-\u9fff々]',v) : continue
    for a in align(v,k):
        for n in range(1,len(idx)+1):
            for s in itertools.combinations(idx,n):
                key=''.join(v[i] if i in s else a[i] for i in range(len(v)))
                if key==v: continue
                if key in SR and (verb or SR[key]-{k} or c>6500): continue
                if not verb: mixr.add((key,k))
                m=re.fullmatch(r'([^ぁ-んー]+)([ぁ-んー]+)',key)
                if m and (m[2] in TAIL and not(m[2] in('そう','よう','たい') and m[1][-1] not in ADJ and c<=6500) or m[1] in ICH and m[2] in AUX): continue
                if not verb:
                    if re.fullmatch(r'[^ぁ-んー][ぁ-ん]|[ぁ-ん][^ぁ-んー]',key) and c>5500: continue
                    if re.match(r'[^ぁ-んー][がをはにのもとで]',key) and c>5300: continue
                if re.fullmatch(r'[おごとはがをにのへでもや][^ぁ-ん]',key): continue
                t=(key,v,p,l); out[t]=min(c,out.get(t,99999))
for t,rs in IDR.items():
    if ids[t[3]][0]=='名詞' and all((t[0],q) in mixr for q in rs): del out[t]
by=collections.defaultdict(list)
for (k,v,p,l),c in out.items(): by[k].append((c,v,p,l))
final=[];simrows=[]
for k,L in by.items():
    L.sort(); seen=[]
    for c,v,p,l in L:
        if k!=v and (c>L[0][0]+2500): break
        if v not in seen:
            if len(seen)>=5: break
            seen.append(v)
        # 同じ読みの2番目以降は、短い読みで順位が下がる「品詞なし」にする
        sec=k!=v and v!=seen[0] and p!='(活用)' and p[:2]!='動詞' and p!='形容詞'
        if sec: simrows.append((k,v,1841,c,5000+2000*max(0,4-len(k)))); p='品詞なし'
        else: simrows.append((k,v,l,c,5000))
        if p!='(活用)': final.append((k,v,p,c))
final=sorted(set(final))
ded={}
for k,v,p,c in final:
    if (k,v,p) not in ded or c<ded[k,v,p]: ded[k,v,p]=c
final=[(k,v,p,c) for (k,v,p),c in ded.items()]
for c in K:
    if not any(k==c==v for k,v,p,_ in final if k==c): final.append((c,c,'名詞',5000)); simrows.append((c,c,1851,5000,5000))
pr={'名詞サ変','名詞形動','名詞','地名','姓','品詞なし'}
best={};verbs=[]
for k,v,p,c in final:
    if p in pr:
        o=best.get((k,v)); n=(p=='品詞なし',c,p)
        if o is None or n<o: best[k,v]=n
    else: verbs.append((k,v,p,c))
R=[(k,v,n[2],n[1]) for (k,v),n in best.items()]+verbs
R.sort(key=lambda r:(r[0],r[2]=='品詞なし',r[3]))

# 注釈は混ぜ書きの語だけに付ける（「思う→思う」のような区切り用の語に付けると、ふだんの変換でも用例欄に出てしまう）
with open(sys.argv[3],'w',encoding='utf-8') as f:
    for k,v,p,c in R: f.write('\t'.join([k,v,p]+(['混ぜ書き変換'] if k!=v else []))+'\n')
print(len(R),'行、混ぜ書き',sum(k!=v for k,v,_,_ in R),'通り、',len({v for k,v,_,_ in R if k!=v}),'語')
