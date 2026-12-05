# Muestras locales

- `demo.pcap`: captura mínima de una consulta DNS a `example.com`.
- `demo.txt`: archivo de texto para File Intelligence.
- `login-demo.pcap`: captura **sintética y segura** para PCAP Intelligence.
  Contiene DNS, intentos de login HTTP en dominios reservados (`example.*`),
  TLS SNI, varios orígenes y puertos. No contiene malware, credenciales reales
  ni tráfico de terceros. Se genera con `generate_login_demo_pcap.py`.
- `generate_login_demo_pcap.py`: script reproducible de la captura anterior.
