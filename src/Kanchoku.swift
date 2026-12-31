// Kanchoku.swift
// -----------------------------------------------------------------------------
// 漢直（漢字の直接入力）の判定（純粋なロジック部。OSのイベントや出力には触れない）
//
// 大岡俊彦氏の「薙刀漢直」の打ち方:
//   漢直キーを押しながら、面を選ぶキー（前置キー）→ 漢字のキー、の順に打つ。
//  ・2打目は、漢直キーを離したあとでもよい
//  ・同じ前置キーを2回打つと取り消し。漢直キーを押した直後の U も取り消し
//  ・漢直キーを単独で押して離したときは、そのキーの本来の働き（かな・英数の切り替え）をする
//  ・（任意）T または R＋T を押したまま右手で打つと、数字を続けて入力できる
//
// 打つ順番だけで決まり、押している時間は関係しない。同時打鍵の判定（Engine.swift）とは独立に動く。
// -----------------------------------------------------------------------------

import Foundation

struct KanchokuFace {
    var name: String
    var prefix: [Int64]            // 面を選ぶキー（どれを打っても同じ面になる）
    var keys: [Int64: String]      // キー → 出力する文字
}

/// 配列ファイルでのキーの名前（文字盤エディタに出る名前と同じ）
let KANCHOKU_KEYS: [(name: String, code: Int64)] = [
    ("Q", 12), ("W", 13), ("E", 14), ("R", 15), ("T", 17), ("Y", 16), ("U", 32), ("I", 34), ("O", 31), ("P", 35), ("@", 33),
    ("A", 0), ("S", 1), ("D", 2), ("F", 3), ("G", 5), ("H", 4), ("J", 38), ("K", 40), ("L", 37), (";", 41), (":", 39),
    ("Z", 6), ("X", 7), ("C", 8), ("V", 9), ("B", 11), ("N", 45), ("M", 46), (",", 43), (".", 47), ("/", 44), ("_", 94),
]
let KANCHOKU_GRID: Set<Int64> = Set(KANCHOKU_KEYS.map { $0.code })

func parseKanchoku(_ data: Data) -> [KanchokuFace]? {
    guard let obj = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
          let arr = obj["faces"] as? [[String: Any]] else { return nil }
    let code = Dictionary(uniqueKeysWithValues: KANCHOKU_KEYS.map { ($0.name, $0.code) })
    var faces: [KanchokuFace] = []
    for f in arr {
        guard let ps = f["prefix"] as? [String], let ks = f["keys"] as? [String: String] else { return nil }
        let prefix = ps.compactMap { code[$0.uppercased()] }
        if prefix.isEmpty || prefix.count != ps.count { return nil }
        var keys: [Int64: String] = [:]
        for (k, v) in ks where !v.isEmpty {
            guard let c = code[k.uppercased()] else { return nil }
            keys[c] = v
        }
        faces.append(KanchokuFace(name: (f["name"] as? String) ?? ps.joined(separator: "/"), prefix: prefix, keys: keys))
    }
    return faces.isEmpty ? nil : faces
}
func serializeKanchoku(_ faces: [KanchokuFace]) -> Data? {
    let name = Dictionary(uniqueKeysWithValues: KANCHOKU_KEYS.map { ($0.code, $0.name) })
    let arr: [[String: Any]] = faces.map { f in
        var keys: [String: String] = [:]
        for (c, v) in f.keys { if let n = name[c] { keys[n] = v } }
        return ["name": f.name, "prefix": f.prefix.compactMap { name[$0] }, "keys": keys]
    }
    return try? JSONSerialization.data(withJSONObject: ["faces": arr], options: [.prettyPrinted, .sortedKeys, .withoutEscapingSlashes])
}

final class Kanchoku {
    enum Action: Equatable {
        case pass                  // 漢直では使わない。ふだんの処理へ渡す
        case swallow               // 漢直で使った（何も出力しない）
        case emit(String)          // 漢字を出力する
        case cancel                // 取り消し（同じ前置キーの2連打、漢直キー直後の U）。「×」を一瞬出して知らせる
        case tapTrigger            // 漢直キーの単独押し。そのキーの本来の働きをさせる
    }
    static let keyU: Int64 = 32, keyR: Int64 = 15, keyT: Int64 = 17

    var faces: [KanchokuFace] = []
    var trigger: Int64 = 104       // 漢直キー（初期値はかなキー）
    var numberHold = false         // T／R＋T を押したまま右手で数字を続けて打つ

    private(set) var held = false          // 漢直キーを押している
    private var struck = false             // 漢直キーを押してから、ほかのキーを打った
    private(set) var prefix: Int64? = nil  // 打ち終えた前置キー（2打目待ち）
    private var swallowed: Set<Int64> = [] // 漢直で使ったので、離したときも飲み込むキー
    private var numberKeys: Set<Int64> = []  // 数字の連続入力に使っている左手のキー
    private var tappedAt: UInt64? = nil      // 漢直キーを単独で押して離した時刻
    /// 漢直キーを離した直後に T を打っても、押しながら打ったものとみなす時間。
    /// T の単打は文字ではなく操作や記号で、かなの打ち始めと紛れないので、T だけの扱いにする
    static let tapGraceNs: UInt64 = 150_000_000
    var counting: Bool { !numberKeys.isEmpty }

    func reset() { tappedAt = nil; held = false; struck = false; prefix = nil; swallowed.removeAll(); numberKeys.removeAll() }
    func cancelPrefix() { prefix = nil }

    private func face(_ p: Int64) -> KanchokuFace? { faces.first { $0.prefix.contains(p) } }

    /// takeHeld: 同時打鍵エンジンで「押したまま、まだ何も出していない」キーがちょうど keys だけなら引き取る（数字の連続入力用）
    func keyDown(_ code: Int64, isRepeat: Bool = false, at t: UInt64 = 0, isPressed: (Int64) -> Bool = { _ in false },
                 takeHeld: (Set<Int64>) -> Bool = { _ in false }) -> Action {
        if isRepeat { return swallowed.contains(code) ? .swallow : .pass }
        let tapped = tappedAt
        tappedAt = nil
        if code == trigger {
            held = true; struck = false; prefix = nil; numberKeys.removeAll()
            swallowed.insert(code)
            return .swallow
        }
        if let p = prefix {
            prefix = nil
            guard KANCHOKU_GRID.contains(code) else { return .pass }   // Space・Enter などは、取り消したうえでふだんの処理へ
            swallowed.insert(code)
            if code == p { return .cancel }                            // 同じ前置キーの2連打＝取り消し
            if let s = face(p)?.keys[code] {
                // 数字の面では、前置キーを押したままなら続けて数字を打てる
                if (p == Kanchoku.keyT || p == Kanchoku.keyR) && swallowed.contains(p) { numberKeys = [p] }
                return .emit(s)
            }
            return .swallow
        }
        if counting, let s = numberText(code, isPressed, takeHeld) { swallowed.insert(code); return .emit(s) }
        if !held, code == Kanchoku.keyT, let tp = tapped, t >= tp, t - tp <= Kanchoku.tapGraceNs, face(code) != nil {
            prefix = code; swallowed.insert(code); return .swallow
        }
        if held {
            let first = !struck
            struck = true
            if face(code) != nil { prefix = code; swallowed.insert(code); return .swallow }
            if first && code == Kanchoku.keyU { swallowed.insert(code); return .cancel }
            return .pass     // 送り仮名を早めに打ったときに、かなが消えないようにする
        }
        if numberHold, let s = numberText(code, isPressed, takeHeld) { swallowed.insert(code); return .emit(s) }
        return .pass
    }
    func keyUp(_ code: Int64, at t: UInt64 = 0) -> Action {
        if numberKeys.contains(code) { numberKeys.removeAll() }
        guard swallowed.remove(code) != nil else { return .pass }
        if code == trigger {
            held = false
            if !struck { tappedAt = t }
            return struck ? .swallow : .tapTrigger
        }
        return .swallow
    }

    private func numberText(_ code: Int64, _ isPressed: (Int64) -> Bool, _ takeHeld: (Set<Int64>) -> Bool) -> String? {
        let T = Kanchoku.keyT, R = Kanchoku.keyR
        if code == T || code == R { return nil }
        if !numberKeys.isEmpty { return face(numberKeys.contains(R) ? R : T)?.keys[code] }
        guard isPressed(T) else { return nil }
        let set: Set<Int64> = isPressed(R) ? [T, R] : [T]
        guard let s = face(set.contains(R) ? R : T)?.keys[code], takeHeld(set) else { return nil }
        numberKeys = set
        return s
    }
}
