
from machine import Pin, SPI, RTC
import time
import dht
import ili9341

# --- Definirane boje ---
BLACK = ili9341.color565(0, 0, 0)
WHITE = ili9341.color565(255, 255, 255)
YELLOW = ili9341.color565(255, 255, 0)
RED = ili9341.color565(255, 0, 0)
GREEN = ili9341.color565(0, 255, 0)
BLUE = ili9341.color565(0, 0, 255)




# PIR senzor: Spojen na GP15
pir = Pin(15, Pin.IN)

# Relej (za LED traku): Spojen na GP14
relej = Pin(14, Pin.OUT) 

# DHT11 senzor: Spojen na GP22
dht_pin = Pin(22)
dht_sensor = dht.DHT11(dht_pin)

# LM393 Senzor osvjetljenja: Spojen na GP21 (Digitalni izlaz DO)
light_sensor_pin = Pin(21, Pin.IN)
LIGHT_CONDITION_FOR_ON = 0 # Senzor daje 0 kada je TAMNO (kada LED treba da se upali)
LIGHT_BRIGHT_VALUE = 1     # Senzor daje 1 kada je SVIJETLO (kada LED NE treba da se upali)


# TFT ekran (ILI9341):
spi = SPI(0, baudrate=40000000, polarity=0, phase=0, sck=Pin(18), mosi=Pin(19))
tft_cs = Pin(17, Pin.OUT)
tft_dc = Pin(16, Pin.OUT)
tft_rst = Pin(20, Pin.OUT)

display = ili9341.Display(spi, tft_cs, tft_dc, tft_rst, 240, 320)

# --- Konfiguracija RTC (Real-Time Clock) ---
rtc = RTC()
# *** VAŽNO: POSTAVI TRENUTNO VRIJEME I DATUM OVDJE ***
# Format: (godina, mjesec, dan, dan_u_sedmici, sat, minuta, sekunda, mikrosekunda)
rtc.datetime((2025, 6, 26, 3, 13, 50, 0, 0)) # <--- OBAVEZNO PRILAGODI OVO NA TRENUTNO VRIJEME!

# --- Varijable za logiku sistema ---
led_relay_active = False    # Prati stanje releja za LED traku (True = ukljucen)
display_active = False      # Prati da li ekran treba biti aktivan i prikazivati sadržaj (True = ukljucen)
last_activity_time = 0      # Vrijeme zadnje detekcije pokreta (koristi se za hold_time za ekran i LED)
hold_time = 10              # Vrijeme zadržavanja (u sekundama)

relej.value(1) # Osigurava da je LED traka isključena na početku
print("Sistem pokrenut. Čekam pokret...")

# --- Glavna petlja ---
while True:
    # 1. Čitanje DHT11 podataka (uvijek ih čitamo)
    temperature = "N/A"
    humidity = "N/A"
    try:
        dht_sensor.measure()
        temperature = dht_sensor.temperature()
        humidity = dht_sensor.humidity()
       
    except OSError as e:
        print("Greška pri čitanju DHT11:", e)
        temperature = "Error"
        humidity = "Error"
       
    # Čitanje stanja LM393 senzora i PIR senzora
    current_light_value = light_sensor_pin.value()
    motion_detected = pir.value() == 1

    # --- Logika za aktivaciju ekrana i LED trake ---
    if motion_detected:
        last_activity_time = time.time() # Ažuriraj vrijeme zadnje aktivnosti
       
        #if not display_active: # Uključi ekran samo ako već nije aktivan
           # display_active = True
            #display.clear(BLACK) # Očisti ekran kad se prvi put upali
        print("Pokret detektovan...")
           
        # Ako je tamno, palimo i LED traku
        if current_light_value == LIGHT_CONDITION_FOR_ON: # LM393 je 0 kad je tamno
            display_active = True
            display.clear(BLACK) # Očisti ekran kad se prvi put upali
            if not led_relay_active: # Samo ako relej već nije upaljen
                relej.value(0) # Uključi LED traku
                led_relay_active = True
                print(" --> Tamno je, LED traka ukljucena.")
        # Ako je svijetlo, LED traka ostaje isključena
        elif current_light_value == LIGHT_BRIGHT_VALUE: # LM393 je 1 kad je svijetlo
            display_active = True
            display.clear(BLACK) # Očisti ekran kad se prvi put upali
            if led_relay_active: # Ako je relej bio upaljen, ugasi ga
                relej.value(1)
                led_relay_active = False
            print(" --> Svijetlo je, LED traka ostaje iskljucena.")

    # --- Ažuriranje prikaza na ekranu (ako je ekran aktivan) ---
    if display_active:
        # Dohvati i formatiraj trenutno vrijeme (uvijek kad je ekran aktivan)
        year, month, day, weekday, hours, minutes, seconds, subseconds = rtc.datetime()
        current_time_str = "{:02d}:{:02d}:{:02d}".format(hours, minutes, seconds)
        current_date_str = "{:02d}.{:02d}.{:04d}".format(day, month, year)

        
        display.clear(BLACK)

        # PRIKAZ DATUMA I VREMENA
        display.draw_text8x8(10, 10, current_date_str, WHITE) # Datum
        display.draw_text8x8(10, 30, current_time_str, WHITE) # Vrijeme

        # PRIKAZ TEMPERATURE I VLAŽNOSTI
        display.draw_text8x8(10, 70, "Temperatura:", WHITE)
        display.draw_text8x8(10, 90, "{} C".format(temperature), WHITE)
        display.draw_text8x8(10, 110, "Vlaznost:", WHITE)
        display.draw_text8x8(10, 130, "{} %".format(humidity), WHITE)

        # PRIKAZ STATUSA OSVJETLJENJA I PORUKE O POKRETU
        if current_light_value == LIGHT_CONDITION_FOR_ON: # Ako je tamno
            display.draw_text8x8(10, 160, "Status osvj.: Tamno", GREEN)
            display.draw_text8x8(10, 180, "Detektovan pokret!", YELLOW)
        else: # Ako je svijetlo (ili bilo koje drugo stanje ako nije tamno)
            display.draw_text8x8(10, 160, "Status osvj.: Svijetlo", RED)
            display.draw_text8x8(10, 180, "LED ISKLJUCEN", RED)
            display.draw_text8x8(10, 200, "Pokret detektovan!", YELLOW) # Dodana poruka o pokretu i kad je svijetlo

    # --- Kontrola gašenja LED trake i ekrana ---
    # Gasi se i LED i ekran ako nema aktivnosti određeno vrijeme
    if display_active and (time.time() - last_activity_time > hold_time):
        print("Nema aktivnosti. Isključujem LED traku i čistim ekran.")
        relej.value(1) # Isključi LED traku
        led_relay_active = False
        display_active = False
        display.clear(BLACK) # Očisti ekran
       
    time.sleep(0.5) # Kratka pauza u petlji


