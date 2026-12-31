// 漢直の判定のテスト。 使い方: tools/kanchoku_test/run.sh
import Foundation

var ng = 0, n = 0
func check(_ name: String, _ got: String, _ want: String) {
    n += 1
    if got != want { ng += 1; print("不合格 \(name): 「\(got)」（正しくは「\(want)」）") }
}
let data = try! Data(contentsOf: URL(fileURLWithPath: CommandLine.arguments[1]))
let faces = parseKanchoku(data)!
let code = Dictionary(uniqueKeysWithValues: KANCHOKU_KEYS.map { ($0.name, $0.code) }).merging(["漢": 104, "空": 49]) { a, _ in a }
let name = Dictionary(uniqueKeysWithValues: code.map { ($1, $0) })

/// 例: "漢+ F J 漢-"。「+」押す /「-」離す / 記号なし=押して離す /「!」長押しの繰り返し。
/// 薙刀式へ渡ったキーは小文字で、和音は [ ] で、漢直キーの単独押しは <漢> で表す
func run(_ script: String, number: Bool = false) -> String {
    let k = Kanchoku(); k.faces = faces; k.numberHold = number
    let e = ChordEngine()
    e.setCombos([(keys: [49, 8], kanaOnly: true), (keys: [3, 38], kanaOnly: true)])
    var out = "", t: UInt64 = 1_000_000_000
    func show(_ ds: [Decision]) {
        for d in ds {
            switch d {
            case .single(let c): out += name[c]!.lowercased()
            case .chord(let s): out += "[" + s.map { name[$0]!.lowercased() }.sorted().joined() + "]"
            case .edit: out += "?"
            }
        }
    }
    func down(_ c: Int64, _ rep: Bool = false) {
        switch k.keyDown(c, isRepeat: rep, at: t, isPressed: e.isPressed, takeHeld: e.takeHeld) {
        case .pass: if !rep { show(e.keyDown(c, at: t)) }
        case .emit(let s): show(e.flush(at: t)); out += s
        case .cancel: show(e.flush(at: t)); out += "×"
        default: break
        }
        t += 40_000_000
    }
    func up(_ c: Int64) {
        switch k.keyUp(c, at: t) {
        case .pass: show(e.keyUp(c, at: t))
        case .tapTrigger: out += "<漢>"
        default: break
        }
        t += 40_000_000
    }
    for tok in script.split(separator: " ").map(String.init) {
        let last = tok.last!
        if tok == "待" { t += 200_000_000; continue }
        if tok.count > 1 && "+-!".contains(last) {
            let c = code[String(tok.dropLast())]!
            if last == "+" { down(c) } else if last == "-" { up(c) } else { down(c, true) }
        } else { down(code[tok]!); up(code[tok]!) }
    }
    show(e.timerFired(at: t + 2_000_000_000))
    return out
}

check("基本", run("漢+ F J 漢-"), "思")
check("左右どちらの前置キーでも", run("漢+ J I 漢- 漢+ F I 漢-"), "考考")
check("2打目は離したあとでもよい", run("漢+ F 漢- J"), "思")
check("2打目と離すのが重なる", run("漢+ F+ 漢- J+ F- J-"), "思")
check("押したまま熟語", run("漢+ F J F I 漢-"), "思考")
check("熟語のロールオーバー", run("漢+ F+ J+ F- F+ J- I+ F- 漢- I-"), "思考")
check("離せば薙刀式に戻る", run("漢+ F J 漢- L"), "思l")
check("送り仮名が早くても消えない", run("漢+ F J L 漢-"), "思l")
check("同じ前置キーの2連打は取り消し", run("漢+ F F 漢- J"), "×j")
check("取り消したあと続けて打てる", run("漢+ F F F J 漢-"), "×思")
check("直後の U は取り消し", run("漢+ U 漢- J"), "×j")
check("漢字のあとの U は BS", run("漢+ F J U 漢-"), "思u")
check("単独押し", run("漢+ 漢-"), "<漢>")
check("単独の長押し", run("漢+ 漢! 漢! 漢-"), "<漢>")
check("漢字キーの長押しで重複しない", run("漢+ F J+ J! J! J- 漢-"), "思")
check("右手だけの面の左手側は何も出ない", run("漢+ T Q 漢- J"), "j")
check("前置のあとの Space は変換", run("漢+ F 空 漢- J"), "空j")
check("離してからの2連打も取り消し", run("漢+ K 漢- K J"), "×j")
check("前のかなが先、取り消しはあと", run("C+ 漢+ F F C- 漢-"), "c×")
check("× の綴りがある", "\(KanchokuTable.code(for: "×") != nil)", "true")
check("T を押したまま続けて数字", run("漢+ T+ 漢- M , . T- J"), "１２３j")
check("漢直キーを押したままでも続けて数字", run("漢+ T+ M , J K T- F J 漢-"), "１２４５思")
check("T の長押しのあとでも数字", run("漢+ T+ T! T! 漢- T! M T! , T-"), "１２")
check("R を押したまま続けて漢数字", run("漢+ R+ 漢- , H R-"), "二十")
check("数字のロールオーバー", run("漢+ T+ 漢- M+ ,+ M- .+ ,- .- T-"), "１２３")
check("数字のあとは薙刀式に戻る", run("漢+ T+ M T- 漢- J K"), "１jk")
check("漢直キーを離した直後の T", run("漢+ 漢- T+ M , T-"), "<漢>１２")
check("離して間が空いた T は単打", run("漢+ 漢- 待 T"), "<漢>t")
check("離した直後の J はかな", run("漢+ 漢- J"), "<漢>j")
check("数字は二打でも", run("漢+ T M T , 漢-"), "１２")
check("漢数字", run("漢+ R , R H 漢-"), "二十")
check("前のかなが押されたままでも、かなが先", run("C+ 漢+ F J C- 漢-"), "c思")
check("前のシフトのかなが先", run("空+ C+ 漢+ F J C- 空- 漢- L"), "[c空]思l")
check("変換の Space が押されたままでも、変換が先", run("空+ 漢+ F J 空- 漢- L"), "空思l")
check("数字の連続入力", run("T+ M , . T-", number: true), "１２３")
check("数字の連続入力はロールオーバーできる", run("T+ M+ ,+ M- .+ ,- .- T-", number: true), "１２３")
check("漢数字の連続入力", run("R+ T+ , H T- R-", number: true), "二十")
check("連続入力のあとは薙刀式に戻る", run("T+ M T- J", number: true), "１j")
check("T の単打はそのまま", run("T", number: true), "t")
check("連続入力がオフなら薙刀式のまま", run("T+ M T-"), "tm")
check("ほかのキーが先に押されていれば数字にしない", run("J+ T+ M T- J-", number: true), "jtm")
check("漢直を使わなければ和音はそのまま", run("F+ J+ J- F-"), "[fj]")

// ローマ字テーブル
check("第1水準の字数", "\(KanchokuTable.level1.count)", "2965")
let extra = Set(faces.flatMap { $0.keys.values }.joined())
let base = try! String(contentsOfFile: CommandLine.arguments[2], encoding: .utf8)
let table = KanchokuTable.merge(into: base, extra: extra)!
let rows = table.split(separator: "\n").filter { !$0.hasPrefix("#") }.map { $0.components(separatedBy: "\t") }
let map = Dictionary(rows.map { ($0[0], $0[1]) }, uniquingKeysWith: { _, _ in "重複" })
let ours = rows.filter { $0[1].count == 1 && KanchokuTable.code(for: $0[1].first!) == $0[0] }
check("漢直の綴りに重複なし", "\(Set(ours.map { $0[0] }).count)", "\(KanchokuTable.level1.union(extra).count)")
check("元の行が残る", "\(base.split(separator: "\n").allSatisfy { table.contains($0 + "\n") })", "true")
check("150字すべてが表で引ける", String(extra.sorted().filter { map[KanchokuTable.code(for: $0) ?? ""] != String($0) }), "")
check("足し直しても同じ", "\(KanchokuTable.merge(into: table, extra: extra) == table)", "true")
check("改行が CRLF でも同じ", "\(KanchokuTable.merge(into: base.replacingOccurrences(of: "\n", with: "\r\n"), extra: extra) == table)", "true")
check("取り込める大きさ（100KB未満）", "\(table.utf8.count < 100 * 1024)", "true")
check("元の綴りとぶつからない", "\(rows.filter { r in r[0].count > 1 && r[0].hasPrefix("q") && r[0].count < 5 && map.keys.contains { $0.count == 5 && $0.hasPrefix(r[0]) } }.count)", "0")
check("表でないファイルは断る", "\(KanchokuTable.merge(into: "こんにちは\n", extra: []) == nil)", "true")
check("英字・絵文字は対象外", "\(KanchokuTable.code(for: "a") == nil && KanchokuTable.code(for: "😀") == nil)", "true")
print("表: \(rows.count) 行, \(table.utf8.count) バイト")

let all = faces.flatMap { $0.keys.values }
check("150字・重複なし", "\(all.count)/\(Set(all).count)", "150/150")
for f in faces {
    for (c, s) in f.keys {
        for p in f.prefix where p != c { check("\(name[p]!)→\(name[c]!)", run("漢+ \(name[p]!) \(name[c]!) 漢-"), s) }
    }
}
let again = parseKanchoku(serializeKanchoku(faces)!)!
check("保存して読み直しても同じ", "\(zip(again, faces).allSatisfy { a, b in a.name == b.name && a.prefix == b.prefix && a.keys == b.keys } && again.count == faces.count)", "true")
print("\(n) 件中 \(n - ng) 件合格")
exit(ng == 0 ? 0 : 1)
