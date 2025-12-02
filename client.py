import socket
import sys

# --- KONFIGURASI ---
SERVER_HOST = '172.18.10.100' 
SERVER_PORT = 12345       # Port yang sama dengan server.py

def run_client():
    try:
        # Correctness: Menggunakan AF_INET dan SOCK_STREAM
        client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        client_socket.connect((SERVER_HOST, SERVER_PORT))
        print(f"*** Terhubung ke Chatbot Matematika di {SERVER_HOST}:{SERVER_PORT} ***")
        print("Ketik 'quit' untuk keluar.")
        
    except ConnectionRefusedError:
        print("ERROR: Koneksi ditolak. Pastikan server berjalan dan IP/Port benar.")
        return
    except socket.gaierror:
        print("ERROR: Alamat server tidak valid.")
        return
    except Exception as e:
        print(f"ERROR: Terjadi kesalahan saat koneksi: {e}")
        return

    while True:
        try:
            # CLI Interaktif
            message = input("Anda: ")
            if message.lower() == 'quit':
                break
                
            if not message.strip():
                continue

            # Mengirim data ke server
            client_socket.sendall(message.encode())

            # Menerima data dari server
            data = client_socket.recv(1024).decode()
            if data:
                print(data)
            else:
                # Server menutup koneksi
                print("Server menutup koneksi.")
                break
                
        except ConnectionResetError:
            print("Koneksi terputus oleh server.")
            break
        except KeyboardInterrupt:
            print("\nKeluar...")
            break
        except Exception as e:
            print(f"Terjadi kesalahan: {e}")
            break

    # Menutup koneksi dengan aman
    client_socket.close()
    print("Koneksi ditutup.")

if __name__ == '__main__':
    run_client()