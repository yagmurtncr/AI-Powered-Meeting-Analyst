import os
import torch
from transformers import pipeline

def load_sentiment_model():
    """
    Türkçe duygu analizi modelini yükler.
    Model: savasy/bert-base-turkish-sentiment-cased
    """
    print("-> Türkçe Duygu Analizi (Sentiment) modeli yükleniyor...")
    
    # CUDA yoksa CPU kullanacak
    device = 0 if torch.cuda.is_available() else -1
    
    try:
        # Türkçe için eğitilmiş popüler ve hafif bir duygu analizi modeli
        sentiment_pipeline = pipeline("sentiment-analysis", model="savasy/bert-base-turkish-sentiment-cased", device=device)
        return sentiment_pipeline
    except Exception as e:
        print(f"[HATA] Duygu analizi modeli yüklenemedi: {e}")
        return None

def analyze_sentiment(text, sentiment_model):
    """
    Verilen metnin duygu analizini yapar (Pozitif / Negatif).
    """
    if not sentiment_model or not text.strip():
        return "N/A"
    
    try:
        # Model maksimum 512 token alabilir, bu yüzden metni güvenli bir şekilde kesiyoruz
        # Türkçe için ortalama 1 kelime ~ 1.5 token
        truncated_text = " ".join(text.split()[:300]) 
        result = sentiment_model(truncated_text)[0]
        
        # 'positive' veya 'negative' döndürür
        label = result['label'].lower()
        score = result['score']
        
        if label == 'positive' or label == 'LABEL_1':
            return f"🟢 Pozitif ({score:.2f})"
        elif label == 'negative' or label == 'LABEL_0':
            return f"🔴 Negatif ({score:.2f})"
        else:
             return f"⚪ Nötr"
             
    except Exception as e:
        print(f"[UYARI] Duygu analizi sırasında hata: {e}")
        return "Hata"

if __name__ == "__main__":
    # Basit bir test
    model = load_sentiment_model()
    test_texts = [
        "Bugün toplantı çok verimli geçti, herkes harika fikirler sundu.",
        "Bu ne biçim iş ya, üç gündür kokudan evde yatamıyoruz, rezalet!",
        "Raporu yarın sabah saat 10'da masamda istiyorum."
    ]
    
    for text in test_texts:
        print(f"\nMetin: {text}")
        print(f"Duygu: {analyze_sentiment(text, model)}")
