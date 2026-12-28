// Dedicated old-slot Hosyond migration image. No scanner or user settings writes.
#if defined(SQW_CYD40_BRIDGE)
#include <Arduino.h>
#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <Preferences.h>
#include <TFT_eSPI.h>
#include "panel_colors.h"
#include "cyd40_ota_tls.h"
#include "ota_core.h"
#include "ota_move.h"

namespace {
TFT_eSPI tft;
constexpr char HOST[] = "mjwgeek.github.io";
constexpr char PREFIX[] = "/SquachWatch-CYD-4.0/";
constexpr uint32_t MAX_IMAGE = 0x100000;
char ssid[33] = {}, pass[65] = {};
uint32_t held = 0;
bool released = false;

void screen(const char* title, const char* line, const char* hint = "") {
    tft.fillScreen(TFT_BLACK); tft.setTextSize(2); tft.setTextColor(TFT_CYAN, TFT_BLACK);
    tft.setCursor(12, 20); tft.println("SQUACHWATCH 4.0"); tft.setTextColor(TFT_WHITE, TFT_BLACK);
    tft.setCursor(12, 73); tft.println(title); tft.setTextSize(1); tft.setCursor(12, 117); tft.println(line);
    tft.setCursor(12, 145); tft.println(hint);
}
void prompt() {
    screen(OtaCore::updaterLayout() ? "FINISH MIGRATION" : "MOVE + UPDATE", "Hold the screen for 2 seconds to continue.", "Keep power connected. USB recovery if interrupted.");
    held = 0; released = false;
}
void fail(const char* why) {
    OtaMove::abort(); WiFi.disconnect(true); memset(pass,0,sizeof pass);
    screen("NOT INSTALLED", why, "Release and hold screen to retry; USB recovery available.");
    held = 0; released = false;
}
bool joinSaved() {
    WiFi.persistent(false); WiFi.mode(WIFI_STA);
    Preferences p;
    if (!p.begin("otawifi", true)) return false;
    const uint8_t n = min((uint8_t)6, p.getUChar("n", 0));
    const uint8_t use = p.getUChar("use",0) < n ? p.getUChar("use",0) : 0;
    for (uint8_t i = 0; i < (n ? n : 1); ++i) {
        char sk[5] = "ssid", pk[5] = "pass";
        if (n) { snprintf(sk,sizeof sk,"s%u",(use+i)%n); snprintf(pk,sizeof pk,"p%u",(use+i)%n); }
        snprintf(ssid,sizeof ssid,"%s",p.getString(sk,"").c_str());
        snprintf(pass,sizeof pass,"%s",p.getString(pk,"").c_str());
        if (!ssid[0]) continue;
        WiFi.begin(ssid,pass[0] ? pass : nullptr);
        const uint32_t begin = millis();
        while (WiFi.status()!=WL_CONNECTED && millis()-begin < 16000) delay(100);
        if (WiFi.status()==WL_CONNECTED) { p.end(); return true; }
        WiFi.disconnect();
    }
    p.end(); return false;
}
// Only fixed-origin HTTPS with an explicit bounded response length, no redirects.
int32_t open(WiFiClientSecure& c, const char* suffix) {
    if (!Cyd40OtaTls::connect(c,HOST,443)) return -1;
    c.printf("GET %s%s%s HTTP/1.1\r\nHost: %s\r\nConnection: close\r\nAccept-Encoding: identity\r\n\r\n", PREFIX,OtaMove::target(),suffix,HOST);
    c.setTimeout(3);
    String status = c.readStringUntil('\n');
    if (!status.startsWith("HTTP/1.1 200 ") && !status.startsWith("HTTP/1.0 200 ")) return -1;
    int32_t len = -1;
    for (int i=0;i<40;++i) {
        String line = c.readStringUntil('\n'); line.trim();
        if (!line.length()) return len;
        if (line.length()>1024) return -1;
        line.toLowerCase();
        if (line.startsWith("transfer-encoding:")) return -1;
        if (line.startsWith("content-length:")) len = line.substring(15).toInt();
    }
    return -1;
}
int readSome(WiFiClientSecure& c,uint8_t* b,size_t want) {
    uint32_t start=millis();
    while (!c.available() && c.connected() && millis()-start < 15000) delay(5);
    int a=c.available(); if (a<=0) return -1;
    return c.read(b,min(want,(size_t)a));
}
void migrate() {
    screen("JOINING WI-FI", "Trying the networks saved in your current firmware.");
    if (!joinSaved()) { fail("No saved network joined. Use USB flasher if needed."); return; }
    if (OtaCore::updaterLayout()) {
        const auto result=OtaCore::handToUpdater(ssid,pass,FIRMWARE_VERSION);
        memset(pass,0,sizeof pass); WiFi.disconnect(true);
        if(result!=OtaCore::Fail::NONE) { fail("Cannot start updater. Use USB recovery."); return; }
        screen("STARTING UPDATER", "Keep power connected."); return;
    }
    if(!OtaMove::can()) { fail("Unexpected layout. Use USB recovery."); return; }
    uint8_t sig[80], data[1024]; int32_t len;
    { WiFiClientSecure c; len=open(c,"-updater.sig");
      if(len<8 || len>=(int)sizeof sig) { fail("Could not obtain updater signature."); return; }
      int read=0; while(read<len) { int k=readSome(c,sig+read,len-read); if(k<=0) {fail("Signature incomplete.");return;} read+=k; } c.stop(); }
    WiFiClientSecure c; const int32_t size=open(c,"-updater.bin");
    if(size<1024 || size>(int32_t)MAX_IMAGE) { fail("Updater image unavailable or oversized.");return; }
    if(OtaMove::begin(size,sig,len)!=OtaCore::Fail::NONE) { fail("Cannot prepare updater slot.");return; }
    screen("DOWNLOADING", "Checking the signed updater. Keep power connected.");
    uint32_t got=0, last=0;
    while(got<(uint32_t)size) {
        const int k=readSome(c,data,min(sizeof data,(size_t)size-got));
        if(k<=0 || !OtaMove::write(data,k)) { c.stop(); fail("Download or flash write failed.");return; }
        got+=k;
        if(got-last>=16384 || got==(uint32_t)size) {
            last=got; tft.fillRect(12,178,tft.width()-24,16,TFT_DARKGREY);
            tft.fillRect(12,178,(tft.width()-24)*got/size,16,TFT_GREEN);
        }
    }
    c.stop(); WiFi.disconnect(true);
    if(OtaMove::finish()!=OtaCore::Fail::NONE) { fail("Updater signature or image invalid."); return; }
    screen("DO NOT UNPLUG", "Rewriting the storage map. USB recovery if interrupted.");
    const auto result=OtaMove::commit(ssid,pass,FIRMWARE_VERSION);
    memset(pass,0,sizeof pass);
    if(result!=OtaCore::Fail::NONE) { fail("Partition change failed. Use USB recovery.");return; }
    screen("RESTARTING", "Keep power connected. Follow the remaining prompts.");
}
}
void setup() {
    Serial.begin(115200); tft.init(); tft.setRotation(1);
    pinMode(TFT_BL,OUTPUT); digitalWrite(TFT_BL,TFT_BACKLIGHT_ON);
    bool inv=false,swap=false; Preferences p;
    if(p.begin("settings",true)) { inv=p.getBool("inv",false); swap=p.getBool("rgbswap",false); p.end(); }
    tft.invertDisplay(PANEL_NEEDS_INVERSION!=inv);
    tft.writecommand(MADCTL_CMD); tft.writedata(madctlRotationBits(1) | (((TFT_RGB_ORDER != TFT_RGB)!=swap) ? MADCTL_BGR:0));
    OtaCore::boot();
    screen("MIGRATION BRIDGE", "Checking initial boot for 30 seconds. Keep power connected.");
}
void loop() {
    OtaCore::tick(millis());
    static bool ready = false;
    if(!ready) { if(millis() < OtaCore::CONFIRM_MS) {delay(20);return;} ready=true; prompt(); }
    if(OtaCore::restartPending()) {delay(20);return;}
    if(tft.getTouchRawZ()<500) { released=true; held=0; }
    else if(released && millis()>OtaCore::CONFIRM_MS) {
        if(!held) held=millis();
        if(millis()-held>=2000) { released=false; held=0; migrate(); }
    }
    delay(20);
}
#endif
