import os
import sys
import PyPDF2
import chromadb
from chromadb.config import Settings
from sentence_transformers import SentenceTransformer
import google.generativeai as genai
from typing import List, Tuple
import time

# Gemini API ayarları
GEMINI_API_KEY = "YOUR_GEMINI_API_KEY_HERE"  # Gemini API anahtarınızı buraya girin

# Embedding modeli
EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"  # Hafif ve hızlı model

# ChromaDB ayarları
CHROMA_DB_PATH = "./chroma_db"
COLLECTION_NAME = "pdf_documents"

# Chunk ayarları
CHUNK_SIZE = 1000  # Karakter sayısı
CHUNK_OVERLAP = 200  # Chunk'lar arası örtüşme

def initialize_gemini(api_key: str):
    """Gemini API'yi başlatır"""
    if api_key == "YOUR_GEMINI_API_KEY_HERE":
        print("UYARI: Gemini API anahtarı ayarlanmamış!")
        print("Lütfen GEMINI_API_KEY değişkenini güncelleyin.")
        return None
    
    try:
        genai.configure(api_key=api_key)
        model = genai.GenerativeModel('gemini-pro')
        print("Gemini API başarıyla başlatıldı.")
        return model
    except Exception as e:
        print(f"Gemini API başlatma hatası: {e}")
        return None

def extract_text_from_pdf(pdf_path: str) -> str:
    """PDF dosyasından metni çıkarır"""
    try:
        text = ""
        with open(pdf_path, 'rb') as file:
            pdf_reader = PyPDF2.PdfReader(file)
            num_pages = len(pdf_reader.pages)
            
            print(f"PDF okunuyor: {num_pages} sayfa...")
            
            for page_num in range(num_pages):
                page = pdf_reader.pages[page_num]
                text += page.extract_text() + "\n"
            
            print(f"PDF'den {len(text)} karakter çıkarıldı.")
            return text
    except Exception as e:
        print(f"PDF okuma hatası: {e}")
        return ""

def chunk_text(text: str, chunk_size: int = CHUNK_SIZE, chunk_overlap: int = CHUNK_OVERLAP) -> List[str]:
    """Metni chunk'lara böler"""
    chunks = []
    start = 0
    
    while start < len(text):
        end = start + chunk_size
        
        # Chunk'ı son kelimeyi tamamlayacak şekilde ayarla
        if end < len(text):
            # Son boşluğa kadar git
            while end > start and text[end] != ' ' and text[end] != '\n':
                end -= 1
            if end == start:
                end = start + chunk_size
        
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        
        # Overlap için geri git
        start = end - chunk_overlap
        if start < 0:
            start = end
    
    print(f"Metin {len(chunks)} chunk'a bölündü.")
    return chunks

def create_embeddings(texts: List[str], model_name: str = EMBEDDING_MODEL) -> List[List[float]]:
    """Metinleri vektör embedding'lere çevirir"""
    print(f"Embedding modeli yükleniyor: {model_name}...")
    model = SentenceTransformer(model_name)
    
    print(f"{len(texts)} metin parçası embedding'e çevriliyor...")
    embeddings = model.encode(texts, show_progress_bar=True)
    
    print(f"Embedding'ler oluşturuldu: {embeddings.shape}")
    return embeddings.tolist()

def setup_chroma_db(db_path: str = CHROMA_DB_PATH, collection_name: str = COLLECTION_NAME):
    """ChromaDB veritabanını kurar"""
    try:
        client = chromadb.PersistentClient(path=db_path)
        
        # Koleksiyon var mı kontrol et
        try:
            collection = client.get_collection(name=collection_name)
            print(f"Mevcut koleksiyon bulundu: {collection_name}")
        except:
            collection = client.create_collection(name=collection_name)
            print(f"Yeni koleksiyon oluşturuldu: {collection_name}")
        
        return client, collection
    except Exception as e:
        print(f"ChromaDB kurulum hatası: {e}")
        return None, None

def store_embeddings(collection, chunks: List[str], embeddings: List[List[float]], pdf_name: str):
    """Embedding'leri ChromaDB'ye kaydeder"""
    try:
        # Mevcut verileri temizle (isteğe bağlı - yorum satırını kaldırarak aktif edebilirsiniz)
        # collection.delete()
        
        ids = [f"{pdf_name}_chunk_{i}" for i in range(len(chunks))]
        metadatas = [{"source": pdf_name, "chunk_id": i} for i in range(len(chunks))]
        
        print(f"ChromaDB'ye {len(chunks)} chunk kaydediliyor...")
        collection.add(
            embeddings=embeddings,
            documents=chunks,
            ids=ids,
            metadatas=metadatas
        )
        
        print(f"Başarıyla {len(chunks)} chunk kaydedildi.")
        return True
    except Exception as e:
        print(f"ChromaDB kayıt hatası: {e}")
        return False

def search_similar_chunks(collection, query: str, embedding_model, top_k: int = 3) -> List[Tuple[str, float]]:
    """Soruya benzer chunk'ları bulur"""
    try:
        # Soruyu embedding'e çevir
        query_embedding = embedding_model.encode([query])[0].tolist()
        
        # Benzer chunk'ları ara
        results = collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k
        )
        
        # Sonuçları formatla
        similar_chunks = []
        if results['documents'] and len(results['documents'][0]) > 0:
            for i, doc in enumerate(results['documents'][0]):
                distance = results['distances'][0][i] if 'distances' in results else 0.0
                similar_chunks.append((doc, 1 - distance))  # Distance'ı similarity'ye çevir
        
        return similar_chunks
    except Exception as e:
        print(f"Arama hatası: {e}")
        return []

def generate_answer(gemini_model, query: str, context_chunks: List[str]) -> str:
    """Gemini ile cevap üretir"""
    if gemini_model is None:
        return "Gemini API başlatılamadı. Lütfen API anahtarını kontrol edin."
    
    try:
        # Context'i birleştir
        context = "\n\n".join([f"[Kaynak {i+1}]: {chunk}" for i, chunk in enumerate(context_chunks)])
        
        # Prompt oluştur
        prompt = f"""Aşağıdaki belgelerden yararlanarak kullanıcının sorusunu cevaplayın.
Sadece verilen belgelerdeki bilgileri kullanın. Eğer cevap belgelerde yoksa, "Belgelerde bu bilgi bulunmamaktadır" deyin.

Belgeler:
{context}

Kullanıcı Sorusu: {query}

Cevap:"""
        
        # Gemini'ye gönder
        response = gemini_model.generate_content(prompt)
        
        return response.text
    except Exception as e:
        return f"Cevap üretme hatası: {e}"

def process_pdf(pdf_path: str, gemini_model, embedding_model):
    """PDF'i işleyip veritabanına kaydeder"""
    print(f"\n{'='*60}")
    print(f"PDF İşleniyor: {pdf_path}")
    print(f"{'='*60}\n")
    
    # PDF'den metin çıkar
    text = extract_text_from_pdf(pdf_path)
    if not text:
        print("PDF'den metin çıkarılamadı!")
        return False
    
    # Metni chunk'lara böl
    chunks = chunk_text(text, CHUNK_SIZE, CHUNK_OVERLAP)
    if not chunks:
        print("Chunk oluşturulamadı!")
        return False
    
    # Embedding'leri oluştur
    embeddings = create_embeddings(chunks, EMBEDDING_MODEL)
    
    # ChromaDB'yi kur
    client, collection = setup_chroma_db()
    if collection is None:
        print("ChromaDB kurulamadı!")
        return False
    
    # Embedding'leri kaydet
    pdf_name = os.path.basename(pdf_path)
    success = store_embeddings(collection, chunks, embeddings, pdf_name)
    
    if success:
        print(f"\n✓ PDF başarıyla işlendi ve veritabanına kaydedildi!")
        return True
    else:
        print(f"\n✗ PDF işleme başarısız!")
        return False

def ask_question(collection, query: str, gemini_model, embedding_model, top_k: int = 3):
    """Kullanıcının sorusunu cevaplar"""
    print(f"\n{'='*60}")
    print(f"Soru: {query}")
    print(f"{'='*60}\n")
    
    # Benzer chunk'ları bul
    print("İlgili bölümler aranıyor...")
    similar_chunks = search_similar_chunks(collection, query, embedding_model, top_k)
    
    if not similar_chunks:
        print("İlgili bölüm bulunamadı!")
        return
    
    print(f"\n{len(similar_chunks)} ilgili bölüm bulundu.\n")
    
    # Chunk'ları göster
    context_chunks = []
    for i, (chunk, similarity) in enumerate(similar_chunks):
        print(f"[Bölüm {i+1}] (Benzerlik: {similarity:.2%})")
        print(f"{chunk[:200]}...\n")
        context_chunks.append(chunk)
    
    # Gemini ile cevap üret
    print("Cevap üretiliyor...\n")
    answer = generate_answer(gemini_model, query, context_chunks)
    
    print(f"{'='*60}")
    print("CEVAP:")
    print(f"{'='*60}")
    print(answer)
    print(f"{'='*60}\n")

def main():
    """Ana fonksiyon"""
    print("=" * 60)
    print("PDF Vector Embedding + RAG Sistemi")
    print("=" * 60)
    
    # Gemini'yi başlat
    gemini_model = initialize_gemini(GEMINI_API_KEY)
    
    # Embedding modelini yükle
    print(f"\nEmbedding modeli yükleniyor: {EMBEDDING_MODEL}...")
    embedding_model = SentenceTransformer(EMBEDDING_MODEL)
    print("Embedding modeli hazır.\n")
    
    # ChromaDB'yi kur
    client, collection = setup_chroma_db()
    if collection is None:
        print("ChromaDB kurulamadı! Program sonlandırılıyor.")
        return
    
    # Menü döngüsü
    while True:
        print("\n" + "=" * 60)
        print("MENÜ:")
        print("1. PDF Yükle ve İşle")
        print("2. Soru Sor")
        print("3. Çıkış")
        print("=" * 60)
        
        choice = input("\nSeçiminiz (1-3): ").strip()
        
        if choice == "1":
            pdf_path = input("PDF dosya yolu: ").strip()
            if os.path.exists(pdf_path):
                process_pdf(pdf_path, gemini_model, embedding_model)
            else:
                print(f"PDF dosyası bulunamadı: {pdf_path}")
        
        elif choice == "2":
            if collection.count() == 0:
                print("Henüz PDF yüklenmemiş! Önce bir PDF yükleyin.")
                continue
            
            query = input("\nSorunuzu girin: ").strip()
            if query:
                ask_question(collection, query, gemini_model, embedding_model)
            else:
                print("Lütfen geçerli bir soru girin.")
        
        elif choice == "3":
            print("Program sonlandırılıyor...")
            break
        
        else:
            print("Geçersiz seçim! Lütfen 1-3 arası bir değer girin.")

if __name__ == "__main__":
    main()

