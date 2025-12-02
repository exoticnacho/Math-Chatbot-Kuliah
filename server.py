import socket
import select
import json
import time
import re
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import numpy as np

# --- KONFIGURASI ---
HOST = '0.0.0.0'  
PORT = 12345      
LOG_FILE = 'server_log.txt'
KB_FILE = 'knowledge_base.json'
SIMILARITY_THRESHOLD = 0.4 # Batas minimal kesamaan untuk dianggap relevan

# --- VARIABEL GLOBAL UNTUK TF-IDF ---
tfidf_vectorizer = None
kb_vectors = None
kb_questions = []

# --- FUNGSI COMPLEXITY: LOGGING ---
def log_activity(message, client_address=None):
    """Mencatat aktivitas server ke konsol dan file log."""
    timestamp = time.strftime("[%Y-%m-%d %H:%M:%S]")
    
    if client_address:
        log_message = f"{timestamp} [Client {client_address[0]}:{client_address[1]}] {message}"
    else:
        log_message = f"{timestamp} [SERVER] {message}"
        
    print(log_message)
    with open(LOG_FILE, 'a') as f:
        f.write(log_message + '\n')

# --- FUNGSI UTAMA Q&A ---
def load_and_prepare_knowledge_base():
    """Memuat basis pengetahuan dan menyiapkan vektor TF-IDF."""
    global tfidf_vectorizer, kb_vectors, kb_questions
    
    try:
        with open(KB_FILE, 'r') as f:
            knowledge_base = json.load(f)
    except FileNotFoundError:
        log_activity(f"ERROR: File {KB_FILE} tidak ditemukan!")
        return None

    # 1. Ekstrak Pertanyaan
    kb_questions = list(knowledge_base.keys())
    
    # 2. Inisialisasi dan Fit Vectorizer
    # Membuat model TF-IDF dari semua pertanyaan di Knowledge Base
    tfidf_vectorizer = TfidfVectorizer()
    kb_vectors = tfidf_vectorizer.fit_transform(kb_questions)
    
    log_activity(f"Basis pengetahuan berhasil dimuat dan {len(kb_questions)} pertanyaan divetokrisasi.")
    return knowledge_base

def get_best_answer_tfidf(query, knowledge_base):
    """
    Mencari jawaban terbaik menggunakan TF-IDF dan Cosine Similarity.
    Ini adalah implementasi fitur Complexity terbaru.
    """
    if not kb_vectors:
        return "ERROR: Basis pengetahuan belum dimuat atau kosong."

    # 1. Transformasi Query Pengguna
    # Query diubah menjadi vektor menggunakan model yang sudah dilatih
    query_vector = tfidf_vectorizer.transform([query])
    
    # 2. Hitung Cosine Similarity
    # Membandingkan vektor query dengan semua vektor pertanyaan di KB
    similarities = cosine_similarity(query_vector, kb_vectors).flatten()
    
    # 3. Cari Indeks Jawaban Terbaik
    best_match_index = np.argmax(similarities)
    best_similarity_score = similarities[best_match_index]
    
    # 4. Filter berdasarkan Threshold
    if best_similarity_score >= SIMILARITY_THRESHOLD:
        best_question = kb_questions[best_match_index]
        return knowledge_base[best_question]
    else:
        return None # Tidak ada jawaban relevan ditemukan

# --- FUNGSI KALKULATOR DAN PROSES UTAMA ---
def solve_math_query(query):
    """Fungsi untuk Kalkulator Aritmatika Sederhana (COMPLEXITY LEVEL 2)."""
    try:
        expression = re.sub(r'^(hitung|solve)\s+', '', query, flags=re.I).strip()
        
        # Validasi keamanan
        if not re.match(r'^[\d\s\+\-\*/\.\(\)]+$', expression):
            return "Error: Ekspresi perhitungan tidak valid."

        result = eval(expression)
        return f"Hasilnya adalah: {result}"
        
    except Exception:
        return "Maaf, saya tidak bisa menghitung ekspresi tersebut. Formatnya harus aritmatika dasar."

def process_query(query, knowledge_base):
    """Memproses pertanyaan (Q&A Konsep atau Kalkulator)."""
    query_lower = query.lower().strip()

    # Cek Kalkulator (Prioritas 1)
    if query_lower.startswith(('hitung', 'solve')):
        return solve_math_query(query_lower)

    # Cek Q&A Konsep menggunakan TF-IDF (Prioritas 2)
    best_answer = get_best_answer_tfidf(query_lower, knowledge_base)

    if best_answer:
        return best_answer
            
    return "Maaf, saya hanya bisa menjawab pertanyaan tentang matematika dasar (konsep/rumus) atau perhitungan aritmatika sederhana. Mohon coba kata kunci lain."

# --- FUNGSI UTAMA SERVER ---
def run_server():
    # Perubahan: Memuat dan menyiapkan TF-IDF di awal
    knowledge_base = load_and_prepare_knowledge_base()
    if knowledge_base is None:
        return # Keluar jika KB gagal dimuat

    server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server_socket.setblocking(0) 

    try:
        server_socket.bind((HOST, PORT))
        server_socket.listen(5)
    except Exception as e:
        log_activity(f"Gagal menginisialisasi server: {e}")
        return

    log_activity(f"Server dimulai di {HOST}:{PORT}")
    
    # Daftar socket yang akan dimonitor oleh select()
    inputs = [server_socket]
    outputs = []
    message_queues = {}
    
    while inputs:
        try:
            readable, writable, exceptional = select.select(inputs, outputs, inputs, 1)

        except select.error as e:
            log_activity(f"Select Error: {e}")
            break

        # Menangani socket yang siap dibaca (koneksi baru atau data)
        for s in readable:
            if s is server_socket:
                # Koneksi baru
                connection, client_address = s.accept()
                connection.setblocking(0)
                inputs.append(connection)
                message_queues[connection] = []
                log_activity("Menerima koneksi baru", client_address)
            
            else:
                # Menerima data dari klien yang sudah terhubung
                client_address = s.getpeername()
                try:
                    data = s.recv(1024).decode().strip()
                except ConnectionResetError:
                    data = '' # Koneksi ditutup paksa
                except Exception as e:
                    log_activity(f"Receive Error: {e}", client_address)
                    data = ''

                if data:
                    log_activity(f"Pertanyaan: '{data}'", client_address)
                    
                    # 1. Proses Query (menggunakan logika TF-IDF baru)
                    response = process_query(data, knowledge_base)
                    
                    # 2. Persiapkan Jawaban untuk dikirim
                    message_queues[s].append(f"Server: {response}")
                    if s not in outputs:
                        outputs.append(s)
                        
                else:
                    # Klien menutup koneksi
                    log_activity("Koneksi ditutup oleh klien", client_address)
                    if s in outputs:
                        outputs.remove(s)
                    inputs.remove(s)
                    s.close()
                    del message_queues[s]
                    
        # Menangani socket yang siap ditulis (mengirim jawaban)
        for s in writable:
            try:
                if message_queues[s]:
                    next_msg = message_queues[s].pop(0)
                    s.sendall(next_msg.encode())
                    log_activity(f"Mengirim Jawaban: '{next_msg}'", s.getpeername())
            except Exception as e:
                log_activity(f"Send Error: {e}", s.getpeername())
                if s in outputs:
                    outputs.remove(s)
                if s in inputs:
                    inputs.remove(s)
                if s in message_queues:
                    del message_queues[s]
                s.close()

        # Menangani socket dengan error
        for s in exceptional:
            log_activity("Penanganan kondisi error untuk", s.getpeername())
            inputs.remove(s)
            if s in outputs:
                outputs.remove(s)
            s.close()
            del message_queues[s]

    log_activity("Server shut down.")
    server_socket.close()

if __name__ == '__main__':
    run_server()