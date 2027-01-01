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
TAIL=set('はがをにへとでものやかねよなだ')|set('から まで です なら には とは では でも とも にも へは へも への との での など だけ しか ほど より くらい ぐらい って たち だった たい たら たり なの のは のが のを のに のも のか かも かな だが だと だろう でき できる いる ある こと もの とき そう よう ごろ ころ ずつ ごと さえ こそ すら いい よい なる なり ながら だし とか なく にて らしい らしく め'.split())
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
        if q in('一般','副詞可能','ナイ形容詞語幹','代名詞') or q=='非自立' and p[2]=='副詞可能' or q=='接尾可能': return '名詞'
        if q=='固有名詞' and p[2]=='地域' and c<=7000: return '地名'
        if q=='固有名詞' and p[2]=='人名' and p[3]=='姓' and c<=6000: return '姓'
        if q=='固有名詞' and p[2]=='人名' and p[3]=='名' and c<=5000: return '名'
        if q=='固有名詞' and p[2] in('組織','一般') and c<=6500: return '固有名詞'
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
# 単独で語になりやすい漢字（人・手・気など）。後に助詞が付いた形を、熟語より優先する
ALONE=set()
for k,l,r,c,v,x in rows:
    q=ids[l]
    if len(v)==1 and not x and q[0]=='名詞' and (q[1] in('一般','副詞可能','代名詞','非自立') and c<=6000 or q[1]=='接尾' and c<=3500): ALONE.add(v)
# 読みの割り当てだけでは引けない熟字訓など
JUKU={('部屋','へや'):['へ','や'],('時計','とけい'):['と','けい'],('景色','けしき'):['け','しき'],('今年','ことし'):['こ','とし'],('世の中','よのなか'):['よ','の','なか'],('大人','おとな'):['おと','な'],('仲間','なかま'):['なか','ま'],('友達','ともだち'):['とも','だち'],('出会い','であい'):['で','あ','い'],('手伝い','てつだい'):['て','つだ','い'],('手伝う','てつだう'):['て','つだ','う'],('真面目','まじめ'):['ま','じ','め'],('素人','しろうと'):['しろ','うと'],('果物','くだもの'):['くだ','もの'],('心地','ここち'):['ここ','ち'],('居心地','いごこち'):['い','ごこ','ち'],('心地よい','ここちよい'):['ここ','ち','よ','い'],('大人しい','おとなしい'):['おと','な','し','い'],('一人暮らし','ひとりぐらし'):['ひと','り','ぐ','ら','し'],('二日酔い','ふつかよい'):['ふつ','か','よ','い'],('大相撲','おおずもう'):['おお','ず','もう'],('今宵','こよい'):['こ','よい'],('七夕','たなばた'):['たな','ばた'],('流行る','はやる'):['は','や','る'],('流行り','はやり'):['は','や','り']}
VI,VM,VN=6600,6600,8500
out={};IDR=collections.defaultdict(set);mixr={}
SR=collections.defaultdict(set);SC={};weak=collections.defaultdict(lambda:True)
for k,l,r,c,v,x in rows:
    if not x and v[:2] not in('思さ','思し','思す','思せ','思そ'): SR[v].add(k); SC[v,k]=min(c,SC.get((v,k),99999))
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
    if c>(VM if verb else VN if len(v)<=4 else 6800) or nk<2 or not idx: continue
    if not verb:
        if nk>6 or c>5500 and re.search(r'[\u4e00-\u9fff々](の|な|や|と|が|を|に|は|も|で)[\u4e00-\u9fff々]',v) : continue
    for a in ([JUKU[v,k]] if (v,k) in JUKU else align(v,k)):
        for n in range(1,len(idx)+1):
            for s in itertools.combinations(idx,n):
                key=''.join(v[i] if i in s else a[i] for i in range(len(v)))
                if key==v: continue
                w=False      # ふだんの文の続き方とも読めるもの。熟語は候補に出すだけにする
                other=SR.get(key,set())-{k}
                if verb:
                    # かな書きのほうがふつうの語（見つける など）は、かな書きのままにする
                    if other or SC.get((key,k),99999)<=c: continue
                elif other:
                    if c>6500: continue
                    w=True
                m=re.fullmatch(r'([^ぁ-んー]+)([ぁ-んー]+)',key)
                if m:
                    one=len(m[1])==1
                    if m[1] in ICH and (m[2] in AUX or m[2] in TAIL): w=True
                    elif m[2] in('そう','よう','たい','い','く'): w=w or m[1][-1] in ADJ
                    elif m[2] in TAIL: w=w or not one or m[1] in ALONE
                if not verb:
                    if re.fullmatch(r'[^ぁ-んー][ぁ-ん]|[ぁ-ん][^ぁ-んー]',key) and c>5500: w=True
                    if re.match(r'[^ぁ-んー][がをはにのもとで]',key) and key[0] in ALONE and c>5300: w=True
                if re.fullmatch(r'[おごとはがをにのへでもや][^ぁ-ん]',key): w=True
                if p in('地名','姓','名','固有名詞') and len(key)==2:      # 「気が（する）」が「気賀」にならないように
                    if (w or key[1] in TAIL) and c>3700: continue
                    w=True
                if w and len(key)==2 and key[1] in 'がをはにのもと' and c>5000: continue      # めったに使わない語は候補にも出さない
                if verb and w: continue
                mixr[key,k,verb]=min(c,mixr.get((key,k,verb),99999))
                t=(key,v,p,l); out[t]=min(c,out.get(t,99999)); weak[t]=weak[t] and w
for t,rs in IDR.items():
    # 交ぜ書きの表記は、漢字の表記のほうがふつうなら入れない（「長い」は「長居」よりふつうなので残す）
    if all(mixr.get((t[0],q,ids[t[3]][0] in('動詞','形容詞')),99999)<out[t] for q in rs): del out[t]
by=collections.defaultdict(list)
for (k,v,p,l),c in out.items(): by[k].append((c,v,p,l))
final=[];simrows=[];idk={k for k,v,p,l in out if k==v}
for k,L in by.items():
    L.sort(); seen=[]; low=min((c for c,v,p,l in L if v!=k),default=0)
    for c,v,p,l in L:
        if k!=v and (c>low+5000): break
        if v not in seen:
            if v!=k:
                if len(seen)>=6: continue
                seen.append(v)
        # 同じ読みの2番目以降は、短い読みで順位が下がる「品詞なし」にする
        # 助詞などの続きとも読めるものも同じ
        sec=k!=v and (v!=seen[0] or k in idk or weak[k,v,p,l]) and p!='(活用)' and p[:2]!='動詞' and p!='形容詞'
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
pr={'名詞サ変','名詞形動','名詞','地名','姓','名','固有名詞','品詞なし'}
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

if len(sys.argv)>4: json.dump(simrows,open(sys.argv[4],'w'),ensure_ascii=False)   # 試算用
