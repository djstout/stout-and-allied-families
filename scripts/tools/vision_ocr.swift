import Foundation
import Vision
import AppKit
// usage: ocr <png>...  -> prints "== file" then recognized lines
for path in CommandLine.arguments.dropFirst() {
    guard let img = NSImage(contentsOfFile: path),
          let cg = img.cgImage(forProposedRect: nil, context: nil, hints: nil) else { print("== \(path) FAILED"); continue }
    let req = VNRecognizeTextRequest()
    req.recognitionLevel = .accurate
    req.usesLanguageCorrection = false
    try? VNImageRequestHandler(cgImage: cg, options: [:]).perform([req])
    print("== \(path)")
    for o in (req.results ?? []) { if let t = o.topCandidates(1).first { print(t.string) } }
}
