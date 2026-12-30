// tinyasr 는 명령줄 도구가 없어 만든 작은 실행 파일. 16kHz 모노 16비트 WAV 여러 개 → 한 줄에 하나씩 JSON.
// 사용: stt-tinyasr 모델.tzf vad.onnx 스레드수 문맥어파일|- 조각.wav…
use std::{env, fs, process};

fn pcm(path: &str) -> Vec<f32> {
    let b = fs::read(path).expect("WAV 읽기 실패");
    let mut i = 12;
    while i + 8 <= b.len() {
        let n = u32::from_le_bytes([b[i + 4], b[i + 5], b[i + 6], b[i + 7]]) as usize;
        if &b[i..i + 4] == b"data" {
            let end = (i + 8 + n).min(b.len());
            return b[i + 8..end].chunks_exact(2).map(|s| i16::from_le_bytes([s[0], s[1]]) as f32 / 32768.0).collect();
        }
        i += 8 + n + (n & 1);
    }
    panic!("WAV 에 소리가 없음");
}

fn json(s: &str) -> String {
    let mut o = String::from("\"");
    for c in s.chars() {
        match c {
            '"' | '\\' => { o.push('\\'); o.push(c) }
            c if (c as u32) < 32 => o.push(' '),
            c => o.push(c),
        }
    }
    o + "\""
}

fn main() {
    let a: Vec<String> = env::args().skip(1).collect();
    if a.len() < 5 { eprintln!("사용: 모델 vad 스레드 문맥어|- wav…"); process::exit(2) }
    let mut m = tinyasr::Models::load_file(&a[0], &a[1]).expect("모델 읽기 실패");
    m.set_threads(a[2].parse().expect("스레드 수"));
    let words = if a[3] == "-" { String::new() } else { fs::read_to_string(&a[3]).expect("문맥어 읽기 실패") };
    let words: Vec<&str> = words.lines().map(str::trim).filter(|w| !w.is_empty()).collect();
    for f in &a[4..] {
        let mut t = tinyasr::Transcription::new(&m, "ko", tinyasr::DEFAULT_BEAM).expect("한국어 모델이 아님");
        if !words.is_empty() { t.set_context_phrases(&words, tinyasr::DEFAULT_CONTEXT_SCORE) }
        t.push(&pcm(f));
        t.finish();
        let mut s = String::new();
        for w in t.by_ref().flatten() {
            if !w.join && !s.is_empty() { s.push(' ') }
            s.push_str(&w.text);
        }
        println!("{{\"file\":{},\"text\":{}}}", json(f), json(&s));
    }
}
