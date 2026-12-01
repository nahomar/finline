// swift mux.swift video.mp4 narration.wav out.mp4 [video_bits_per_second]: H.264 video + AAC narration in one mp4.
import AVFoundation
let a = CommandLine.arguments, bps = a.count > 4 ? Int(a[4])! : 3_500_000
let v = AVURLAsset(url: URL(fileURLWithPath: a[1])), n = AVURLAsset(url: URL(fileURLWithPath: a[2]))
let sem = DispatchSemaphore(value: 0)
Task {
  try? FileManager.default.removeItem(atPath: a[3])
  let vt = try await v.loadTracks(withMediaType: .video)[0], at = try await n.loadTracks(withMediaType: .audio)[0]
  let vr = try AVAssetReader(asset: v), ar = try AVAssetReader(asset: n)
  let vro = AVAssetReaderTrackOutput(track: vt, outputSettings: [kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_32BGRA])
  let aro = AVAssetReaderTrackOutput(track: at, outputSettings: [AVFormatIDKey: kAudioFormatLinearPCM, AVLinearPCMBitDepthKey: 16, AVLinearPCMIsFloatKey: false, AVLinearPCMIsBigEndianKey: false, AVSampleRateKey: 44100, AVNumberOfChannelsKey: 1])
  vr.add(vro); ar.add(aro)
  let w = try AVAssetWriter(url: URL(fileURLWithPath: a[3]), fileType: .mp4)
  let vi = AVAssetWriterInput(mediaType: .video, outputSettings: [AVVideoCodecKey: AVVideoCodecType.h264, AVVideoWidthKey: 1920, AVVideoHeightKey: 1080,
    AVVideoCompressionPropertiesKey: [AVVideoAverageBitRateKey: bps, AVVideoProfileLevelKey: AVVideoProfileLevelH264HighAutoLevel, AVVideoMaxKeyFrameIntervalKey: 60]])
  let ai = AVAssetWriterInput(mediaType: .audio, outputSettings: [AVFormatIDKey: kAudioFormatMPEG4AAC, AVSampleRateKey: 44100, AVNumberOfChannelsKey: 1, AVEncoderBitRateKey: 96000])
  w.add(vi); w.add(ai); w.startWriting(); vr.startReading(); ar.startReading(); w.startSession(atSourceTime: .zero)
  func pump(_ inp: AVAssetWriterInput, _ out: AVAssetReaderTrackOutput, _ q: String) async {
    await withCheckedContinuation { (c: CheckedContinuation<Void, Never>) in
      inp.requestMediaDataWhenReady(on: DispatchQueue(label: q)) {
        while inp.isReadyForMoreMediaData {
          if let s = out.copyNextSampleBuffer() { inp.append(s) } else { inp.markAsFinished(); c.resume(); return }
        }
      }
    }
  }
  async let p1: Void = pump(vi, vro, "v"); async let p2: Void = pump(ai, aro, "a"); _ = await (p1, p2)
  await w.finishWriting(); print("status", w.status.rawValue, w.error?.localizedDescription ?? "ok"); sem.signal()
}
sem.wait()
