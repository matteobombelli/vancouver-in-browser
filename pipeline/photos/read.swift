// Text in photos, read on this Mac by Apple's Vision. swiftc -O read.swift -o read; ./read FOLDER < ids > lines
// One line per text: id, confidence, then the four corners (top left, top right, bottom right, bottom left) as shares of width and height from the top left, then the text.
import Foundation
import Vision
import ImageIO
let dir = CommandLine.arguments[1]; var ids: [String] = []; while let l = readLine() { ids.append(l) }
let lock = NSLock(), gate = DispatchSemaphore(value: 3), all = DispatchGroup()
for id in ids {
  gate.wait(); all.enter()
  DispatchQueue.global().async { autoreleasepool {
    defer { gate.signal(); all.leave() }
    guard let s = CGImageSourceCreateWithURL(URL(fileURLWithPath: "\(dir)/\(id).jpg") as CFURL, nil), let im = CGImageSourceCreateImageAtIndex(s, 0, nil) else { return }
    let r = VNRecognizeTextRequest(); r.recognitionLevel = .accurate; r.usesLanguageCorrection = false; r.minimumTextHeight = 0.02; r.recognitionLanguages = ["en-US"]
    try? VNImageRequestHandler(cgImage: im).perform([r]); var out = "\(id)\t0\t0\t0\t0\t0\t0\t0\t0\t0\t\n"      // read, whether or not it holds any text
    for o in r.results ?? [] {
      guard let t = o.topCandidates(1).first else { continue }
      let c = [o.topLeft, o.topRight, o.bottomRight, o.bottomLeft].map { String(format: "%.4f\t%.4f", $0.x, 1 - $0.y) }.joined(separator: "\t")
      out += "\(id)\t\(String(format: "%.2f", t.confidence))\t\(c)\t\(t.string.replacingOccurrences(of: "\t", with: " "))\n"
    }
    lock.lock(); FileHandle.standardOutput.write(out.data(using: .utf8)!); lock.unlock()
  } }
}
all.wait()
