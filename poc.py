import os
import warnings
from dataclasses import asdict
from pathlib import Path
from dotenv import load_dotenv

from ffmpeg_utils import configure_local_ffmpeg
from meeting_nlp import build_meeting_report, save_report
from meeting_pipeline import MeetingAnalysisPipeline, PipelineConfig
from report_printer import print_report_summary, print_segments

# Uyarıları gizle (Pyannote ve Whisper bazen çok fazla teknik uyarı basar)
warnings.filterwarnings("ignore")

# .env dosyasından HF_TOKEN'ı yükle
load_dotenv()
HF_TOKEN = os.getenv("HF_TOKEN")


def run_poc(audio_path="test.wav"):
    if not os.path.exists(audio_path):
        print(f"\n[HATA] '{audio_path}' bulunamadı!")
        print("Lütfen projeye kısa bir ses dosyası ekleyin ve adını 'test.wav' yapın.")
        return

    ffmpeg_bin = configure_local_ffmpeg(Path(__file__).resolve().parent)
    if ffmpeg_bin:
        print(f"-> Lokal FFmpeg bulundu ve PATH'e eklendi: {ffmpeg_bin}")

    print("\n[1/3] Modeller Yükleniyor... (Bu işlem ilk seferde biraz sürebilir, modeller indirilir)")
    try:
        pipeline = MeetingAnalysisPipeline(
            PipelineConfig(
                hf_token=HF_TOKEN,
                whisper_model_name=os.getenv("WHISPER_MODEL_NAME", "medium"),
                max_analysis_duration_seconds=int(os.getenv("MAX_ANALYSIS_DURATION_SECONDS", "180")),
            )
        ).load()
    except Exception as e:
        print(f"\n[HATA] Pyannote yüklenemedi. Token'ı ve Hugging Face izinlerini kontrol edin.\nDetay: {e}")
        return

    print("\n[2/3] Ses İşleniyor...")
    analyzed_segments = pipeline.analyze_audio(audio_path)
    
    print("\n[3/3] Sonuçlar Birleştiriliyor (Hizalama ve Duygu Analizi)...\n")
    print("="*60)
    print(" AKILLI TOPLANTI ANALİSTİ - POC ÇIKTISI")
    print("="*60)
    print_segments(analyzed_segments)
    print("="*60)

    report = build_meeting_report(audio_path, analyzed_segments)
    if pipeline.last_preprocess_result:
        report["preprocessing"] = asdict(pipeline.last_preprocess_result)
    json_path, md_path = save_report(report)

    print_report_summary(report)
    print(f"\nRaporlar kaydedildi:\n- {json_path}\n- {md_path}")
    print("\nİşlem Tamamlandı!")

if __name__ == "__main__":
    import sys
    audio_file = sys.argv[1] if len(sys.argv) > 1 else "dataset/1059856.mp3"
    run_poc(audio_file)
