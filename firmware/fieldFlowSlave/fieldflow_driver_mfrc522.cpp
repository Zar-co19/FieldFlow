
#include "fieldflow_driver_mfrc522.h"

MFRC522Driver::MFRC522Driver()
{
    reader_ = nullptr;
    ssPin_ = 255;
    rstPin_ = 255;
    initialized_ = false;
}

MFRC522Driver::~MFRC522Driver()
{
    if (reader_ != nullptr)
    {
        delete reader_;
        reader_ = nullptr;
    }
}

bool MFRC522Driver::begin(uint8_t pin)
{
    // Kompatibilitas dengan interface lama.
    // Pin yang diberikan dianggap sebagai SS/CS.
    ssPin_ = pin;

    // Default reset pin. Sebaiknya tentukan lewat manifest.
    rstPin_ = 27;

    return initializeReader();
}

bool MFRC522Driver::begin(JsonObject config)
{
    JsonObject resources =
        config["resources"].as<JsonObject>();

    if (resources.isNull())
        return false;

    JsonObject ssResource =
        resources["ss"].as<JsonObject>();

    JsonObject rstResource =
        resources["rst"].as<JsonObject>();

    if (ssResource.isNull() || rstResource.isNull())
        return false;

    ssPin_ = ssResource["gpio"] | 255;
    rstPin_ = rstResource["gpio"] | 255;

    if (ssPin_ == 255 || rstPin_ == 255)
        return false;

    if (ssPin_ == rstPin_)
        return false;

    return initializeReader();
}

bool MFRC522Driver::initializeReader()
{
    initialized_ = false;

    if (ssPin_ == 255 || rstPin_ == 255)
        return false;

    pinMode(ssPin_, OUTPUT);
    digitalWrite(ssPin_, HIGH);

    pinMode(rstPin_, OUTPUT);
    digitalWrite(rstPin_, HIGH);

    // Menggunakan SPI default board.
    // Jangan memanggil SPI.begin() berulang kali untuk
    // setiap instance apabila SPI Bus Manager sudah tersedia.
    SPI.begin();

    if (reader_ != nullptr)
    {
        delete reader_;
        reader_ = nullptr;
    }

    reader_ = new MFRC522(ssPin_, rstPin_);

    if (reader_ == nullptr)
        return false;

    reader_->PCD_Init();
    delay(50);

    byte version =
        reader_->PCD_ReadRegister(reader_->VersionReg);

    initialized_ =
        (version != 0x00 && version != 0xFF);

    return initialized_;
}

bool MFRC522Driver::read(JsonObject out)
{
    if (!initialized_ || reader_ == nullptr)
    {
        out["status"] = "driver_not_ready";
        out["card_present"] = false;
        return false;
    }

    if (!reader_->PICC_IsNewCardPresent() ||
        !reader_->PICC_ReadCardSerial())
    {
        out["status"] = "no_card";
        out["card_present"] = false;
        out["uid"] = nullptr;
        out["uid_size"] = 0;

        return true;
    }

    String uid;
    uid.reserve(reader_->uid.size * 2);

    for (byte i = 0; i < reader_->uid.size; i++)
    {
        if (reader_->uid.uidByte[i] < 0x10)
            uid += '0';

        uid += String(reader_->uid.uidByte[i], HEX);
    }

    uid.toUpperCase();

    MFRC522::PICC_Type cardType =
        reader_->PICC_GetType(reader_->uid.sak);

    out["status"] = "card_detected";
    out["card_present"] = true;
    out["uid"] = uid;
    out["uid_size"] = reader_->uid.size;
    out["card_type"] =
        reader_->PICC_GetTypeName(cardType);

    reader_->PICC_HaltA();
    reader_->PCD_StopCrypto1();

    return true;
}

const char* MFRC522Driver::type()
{
    return "MFRC522";
}
