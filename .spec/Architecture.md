# System Architecture & Topology — SAANJH

**Project:** SAANJH  
**Scope:** Energy, Communications, API/UI, and Policy Mesh

---

## 1. End-to-End Architecture

```mermaid
flowchart TB
    subgraph UTILITY["DISCOM & Utility Layer (Simulated / Adapter Ready)"]
        MV["11 kV Substation Feeder"]
        HES["RDSS Smart Meter HES / MDM\n(Load-Limit Modelled in Simulation)"]
        ADMS["Utility VTN / DERMS\n(OpenADR 2.0b XML Helper: gateway/openadr.py)"]
    end

    subgraph DT_SITE["Distribution Transformer Tier (100 kVA Site)"]
        DT["100 kVA DT + Feeder Meter"]
        BESS["Community BESS Model\n(100 kWh / 40 kW Second-Life LFP)"]
        GW["SAANJH CM4 Edge Gateway\n• gateway/service.py (Live + Replay)\n• dispatch.py & safety.py (70% Reserve Gate)\n• SQLite3 (6 tables) + CSV + backup.py"]
    end

    subgraph SERVICES["Forecasting, API & Verification"]
        SIM["Simulation & Contracts\n(simulation/ + Pydantic + PyPSA)"]
        FC["Forecasting Engine\n(Chronos-2 / XGBoost / CQR)"]
        API["FastAPI Replay Server (backend/main.py)\n+ OpenAPI (docs/openapi.json)"]
        CONSOLES["Streamlit 7-Tab Evidence Console\n+ React 18 Operator/Field/USSD App"]
    end

    subgraph HOMES["Neighbourhood Consumers (200–250 Homes)"]
        SM["RDSS Smart Meter (Essential Band)"]
        ESS["Essential Circuits (<= 500 W)"]
        FLEX["Deferrable Heavy Loads (AC, Pump, Geyser)"]
        subgraph INV_NODES["Inverter Homes (RAK4631 <=12 V DC Bench Prototype)"]
            NODE["RAK4631 Node (nRF52840 + SX1262)\n+ INA226 0.05 Ω Shunt + Button"]
            RELAY["Fail-Safe NC Relay"]
            BAT["Home Inverter Battery (70% Lock)"]
        end
    end

    MV --> DT
    DT --> BESS
    DT --> SM
    SM --> ESS
    SM --> FLEX
    SM --> RELAY
    RELAY --> BAT
    BAT --> ESS

    NODE <-->|"LoRa P2P 865.0625 MHz (CRC-16)"| GW
    GW <-->|"OpenADR 2.0b XML (mTLS planned)"| ADMS
    GW -.->|"Load-Limit Profile Requests"| HES
    HES -.->|"Essential Band Limits"| SM
    SIM --> API --> CONSOLES
    FC --> SIM
    GW -->|"SQLite / replay & live JSON"| CONSOLES
```

## 2. Two Execution Scopes (No Over-Claiming)

1. **Year-Long DT Simulation (`simulation/dispatcher.py` — `DeficitDispatcher`):**
   Models the full 7-step priority ladder across 200–250 homes:
   (1) hold rebound -> (2) open inverter relays above `70%` reserve -> (3) defer actuated appliances / shift AC setpoints -> (4) community BESS full support -> (5) smart-meter essential band ladder (`1000 W -> 750 W -> 500 W`) -> (6) reserved community BESS protection for essential floors -> (7) fair single-home rotation (critical loads last).
2. **Physical Hardware-in-the-Loop Gateway & Bench Firmware (`gateway/` + `firmware/rak4631_node/`):**
   Implements and exercises the **inverter-relay control path** end-to-end (LoRa packet framing, gateway safety supervisor, 15-minute `GatewayDispatcher`, node firmware 70% reserve + persistent LittleFS opt-out lock, SQLite/CSV evidence logging) against the 154 kW stress profile. Utility HES load limiting, community BESS hardware CAN/Modbus drivers, and field radio trials remain simulated/planned rather than live hardware.
