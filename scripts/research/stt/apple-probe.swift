import Foundation
import Speech
import AVFoundation
import CoreMedia
@main struct Main {
 static func main() async throws {
  let started=Date()
  let path=CommandLine.arguments[1]
  let locale=CommandLine.arguments.count>2 ? CommandLine.arguments[2] : "zh_CN"
  let transcriber=SpeechTranscriber(locale:Locale(identifier:locale),preset:.transcription)
  let analyzer=SpeechAnalyzer(modules:[transcriber])
  let task=Task { () throws -> [[String:Any]] in
   var rows=[[String:Any]]()
   for try await result in transcriber.results {
    rows.append(["text":String(result.text.characters),"start":CMTimeGetSeconds(result.range.start),"end":CMTimeGetSeconds(CMTimeRangeGetEnd(result.range))])
   }
   return rows
  }
  let file=try AVAudioFile(forReading:URL(fileURLWithPath:path))
  try await analyzer.start(inputAudioFile:file,finishAfterFile:true)
  let rows=try await task.value
  let out:[String:Any]=["locale":locale,"audio":path,"seconds":Date().timeIntervalSince(started),"segments":rows,"text":rows.map{$0["text"] as! String}.joined()]
  let data=try JSONSerialization.data(withJSONObject:out,options:[.sortedKeys])
  print(String(decoding:data,as:UTF8.self))
 }
}
