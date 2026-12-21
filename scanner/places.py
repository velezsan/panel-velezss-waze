#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Reglas para revisar los places (venues) de Waze en México.

Son las dos reglas que Santiago ya usa en su userscript "WME MX Toolkit":

  1) Nombres mal escritos: se corre su misma funcion fixGrammar.
  2) Places sin direccion: no tienen calle, o la calle no tiene nombre.

La ortografia es un PORT LITERAL del JavaScript de su script, incluidos sus
diccionarios y sus rarezas. Se hizo asi a proposito: la lista del panel tiene
que proponer exactamente lo mismo que propondria su script al pasar por el
place, si no serian dos criterios distintos para el mismo trabajo. Hay una
prueba (prueba_places.py) que compara contra las salidas reales del navegador.
"""

import re

# ---------------------------------------------------------------------------
# Diccionarios, copiados tal cual del userscript
# ---------------------------------------------------------------------------
ACCENT_FIXES = {
    "mexico": "México", "aguascalientes": "Aguascalientes", "baja california": "Baja California",
    "campeche": "Campeche", "chiapas": "Chiapas", "chihuahua": "Chihuahua", "coahuila": "Coahuila",
    "colima": "Colima", "durango": "Durango", "guanajuato": "Guanajuato", "guerrero": "Guerrero",
    "hidalgo": "Hidalgo", "jalisco": "Jalisco", "michoacan": "Michoacán", "morelos": "Morelos",
    "nayarit": "Nayarit", "nuevo leon": "Nuevo León", "oaxaca": "Oaxaca", "puebla": "Puebla",
    "queretaro": "Querétaro", "quintana roo": "Quintana Roo", "san luis potosi": "San Luis Potosí",
    "sinaloa": "Sinaloa", "sonora": "Sonora", "tabasco": "Tabasco", "tamaulipas": "Tamaulipas",
    "tlaxcala": "Tlaxcala", "veracruz": "Veracruz", "yucatan": "Yucatán", "zacatecas": "Zacatecas",
    "cdmx": "CDMX", "merida": "Mérida", "cancun": "Cancún", "leon": "León",
    "guadalajara": "Guadalajara", "monterrey": "Monterrey", "tijuana": "Tijuana", "toluca": "Toluca",
    "zapopan": "Zapopan", "naucalpan": "Naucalpan", "ecatepec": "Ecatepec",
    "nezahualcoyotl": "Nezahualcóyotl", "tlalnepantla": "Tlalnepantla", "coyoacan": "Coyoacán",
    "tlalpan": "Tlalpan", "iztapalapa": "Iztapalapa", "azcapotzalco": "Azcapotzalco",
    "xochimilco": "Xochimilco", "cuernavaca": "Cuernavaca", "hermosillo": "Hermosillo",
    "saltillo": "Saltillo", "mexicali": "Mexicali", "culiacan": "Culiacán", "mazatlan": "Mazatlán",
    "acapulco": "Acapulco", "puerto vallarta": "Puerto Vallarta", "cordoba": "Córdoba",
    "orizaba": "Orizaba", "jalapa": "Xalapa", "villahermosa": "Villahermosa",
    "tuxtla gutierrez": "Tuxtla Gutiérrez", "tepic": "Tepic", "pachuca": "Pachuca",
    "obregon": "Obregón", "clinica": "Clínica", "modulo": "Módulo", "policia": "Policía",
    "estacion": "Estación", "terminal": "Terminal", "publica": "Pública", "jardin": "Jardín",
    "cafe": "Café", "numero": "Número", "salon": "Salón", "almacen": "Almacén",
    "direccion": "Dirección", "atencion": "Atención", "educacion": "Educación",
    "asociacion": "Asociación", "paraiso": "Paraíso", "republica": "República",
    "tecnologico": "Tecnológico", "universidad": "Universidad", "escuela": "Escuela",
    "colegio": "Colegio", "instituto": "Instituto", "facultad": "Facultad", "kinder": "Kínder",
    "hospital": "Hospital", "farmacia": "Farmacia", "consultorio": "Consultorio",
    "laboratorio": "Laboratorio", "restaurante": "Restaurante", "taqueria": "Taquería",
    "panaderia": "Panadería", "tortilleria": "Tortillería", "taller": "Taller",
    "mecanico": "Mecánico", "refaccionaria": "Refaccionaria", "gasolinera": "Gasolinera",
    "tienda": "Tienda", "abarrotes": "Abarrotes", "super": "Súper", "mercado": "Mercado",
    "plaza": "Plaza", "centro": "Centro", "fraccionamiento": "Fraccionamiento",
    "residencial": "Residencial", "colonia": "Colonia", "barrio": "Barrio", "unidad": "Unidad",
    "deportiva": "Deportiva", "habitacional": "Habitacional", "condominio": "Condominio",
    "edificio": "Edificio", "torre": "Torre", "oficina": "Oficina", "despacho": "Despacho",
    "carpinteria": "Carpintería", "cenaduria": "Cenaduría",
    "jose": "José", "maria": "María", "jesus": "Jesús", "angel": "Ángel", "monica": "Mónica",
    "oscar": "Óscar", "martin": "Martín", "victor": "Víctor", "raul": "Raúl", "andres": "Andrés",
    "hector": "Héctor", "cesar": "César", "garcia": "García", "martinez": "Martínez",
    "gonzalez": "González", "rodriguez": "Rodríguez", "lopez": "López", "perez": "Pérez",
    "sanchez": "Sánchez", "fernandez": "Fernández", "ramirez": "Ramírez", "torres": "Torres",
    "flores": "Flores", "rivera": "Rivera", "gomez": "Gómez", "diaz": "Díaz", "cruz": "Cruz",
    "reyes": "Reyes", "morales": "Morales", "ortiz": "Ortiz", "gutierrez": "Gutiérrez",
    "chavez": "Chávez", "ramos": "Ramos", "alvarez": "Álvarez", "castillo": "Castillo",
    "jimenez": "Jiménez", "vazquez": "Vázquez", "nuñez": "Núñez",
    "kfc": "KFC", "burger king": "Burger King", "mcdonalds": "McDonald's",
    "mcdonald's": "McDonald's", "subway": "Subway", "starbucks": "Starbucks",
    "dominos": "Domino's Pizza", "pizza hut": "Pizza Hut", "little caesars": "Little Caesars",
    "sanborns": "Sanborns", "chilis": "Chili's", "italiannis": "Italianni's",
    "7-eleven": "7-Eleven", "seven eleven": "7-Eleven", "extra": "Tiendas Extra",
    "circulo k": "Círculo K", "chedraui": "Chedraui", "soriana": "Soriana", "aurrera": "Bodega Aurrerá", "superama": "Superama", "costco": "Costco", "sams": "Sam's Club",
    "city club": "City Club", "liverpool": "Liverpool",
    "palacio de hierro": "El Palacio de Hierro", "sears": "Sears", "coppel": "Coppel",
    "elektra": "Elektra", "woolworth": "Woolworth",
    "home depot": "The Home Depot", "office depot": "Office Depot", "officemax": "OfficeMax",
    "autozone": "AutoZone", "farmacia guadalajara": "Farmacia Guadalajara",
    "farmacia del ahorro": "Farmacia del Ahorro", "farmacias similares": "Farmacias Similares",
    "bbva": "BBVA", "bancomer": "BBVA", "citibanamex": "Banamex", "banamex": "Banamex",
    "santander": "Santander", "hsbc": "HSBC", "scotiabank": "Scotiabank", "banorte": "Banorte",
    "inbursa": "Inbursa", "banco azteca": "Banco Azteca", "telcel": "Telcel",
    "movistar": "Movistar", "at&t": "AT&T", "megacable": "Megacable", "izzi": "Izzi",
    "totalplay": "Totalplay", "sky": "SKY", "dish": "Dish", "infinitum": "Infinitum",
    "bp": "BP", "shell": "Shell", "mobil": "Mobil", "g500": "G500",
    "repsol": "Repsol", "imss": "IMSS", "issste": "ISSSTE", "cfe": "CFE", "cac": "CAC",
    "fedex": "FedEx", "l'occitane": "L'Occitane", "hotel hi": "Hotel hi",
    "firstcash": "FirstCash", "cargogas": "CargoGas", "banregio": "BanRegio",
    "todogas": "TodoGas", "ecovia": "EcoVía",
}

ALLOWED = {
    # siglas revisadas 2026-11-19
    "CEIAC", "AZTK", "CIDAT", "CLCE", "LORSA", "CIBAR", "ZOKKO", "PISAF", "SSEM", "GABEN",
    "DECUM", "TAPTA", "UINET", "TROX", "AEVUM", "KVP", "KSB", "IACSA", "CLM", "RCS", "EMG",
    "VLM", "GTX", "TTR", "THN", "MIKOH", "BREC", "IVORA",
    # diciembre de 2026: Santiago confirma que UNESCO es sigla y va en mayúsculas
    "UNESCO",
    "IMSS", "UMF", "HGZ", "HGR", "UMAE", "ISSSTE", "INSABI", "SS", "COFEPRIS", "DIF", "NSS",
    "CURP", "CRIT", "INAPAM", "CONADIC", "SAT", "SHCP", "RFC", "ISR", "IVA", "IEPS", "ISAN",
    "UMA", "SMV", "CLABE", "CNBV", "CONDUSEF", "CONSAR", "AFORE", "SIEFORE", "BMV", "BIVA",
    "PIB", "INPC", "FOBAPROA", "IPAB", "FONACOT", "INFONAVIT", "FOVISSSTE", "PROFECO",
    "SEGOB", "SRE", "SEDENA", "SEMAR", "SSPC", "SEP", "SEMARNAT", "SENER", "SE", "SADER",
    "SICT", "STPS", "SEDATU", "SECTUR", "SFP", "CJF", "SCJN", "TEPJF", "FGR", "PGR", "GN",
    "MP", "PDI", "SSC", "C5", "SSP", "DOF", "INE", "CNDH", "INEGI", "CONEVAL", "INAI",
    "COFECE", "IFT", "CFE", "CONAGUA", "CONAFOR", "CONANP", "CAPUFE", "ASA", "AICM", "AIFA",
    "C.F.E.", "UNAM", "IPN", "UAM", "ITESM", "TEC", "ITAM", "CONAHCYT", "INBAL", "INAH",
    "COMIPEMS", "CENEVAL", "UANL", "UAQ", "INEA", "CBTIS", "MORENA", "PRI", "PRD", "PVEM",
    "PT", "MC", "CDMX", "SLP", "ZIM", "ZMVM", "KFC", "CAC", "XXI", "HSBC", "BBVA", "BMW",
    "VW", "DHL", "UPS", "SCT", "HEB", "GMC", "CPA", "S.A.", "C.V.", "S.C.", "A.C.", "S.A.B.",
    "S.A.P.I.", "S.R.L.", "I.A.P.", "II", "III", "IV", "VI", "VII", "VIII", "IX", "KTM",
    "AM", "PM", "SA", "CV", "SC", "AC", "SAPI", "LLC", "INC", "SOS", "IAP", "MG", "RTP", "AT&T",
    # las va agregando Santiago conforme salen en el panel
    "ES", "UAS", "ABL", "CEDIS", "CMD", "HNI", "MIT", "DSPM", "HGSZMF",
    "ABC", "CAM", "FMA", "CEA",
    # Sexta tanda: propuesta automática sobre las 1,771 que quedaban, para no
    # revisarlas una por una. Aquí las que son claramente siglas: sin vocales,
    # de tres letras o menos, o instituciones y empresas conocidas.
    "+GF+", "A.C", "A.G.", "A.R.", "AAM", "AB", "ABA", "ABB", "ABS", "ABX", "AC.", "ACE",
    "ACM", "ACN", "ACQ", "ACV", "ADESA", "ADF", "ADS", "AEM", "AER", "AF", "AFL", "AFS",
    "AGE", "AGM", "AHLĀ", "AI", "AIG", "AK", "ALD", "ALMEX", "ALP", "ALV", "AMD", "AME",
    "AMI", "AMP", "AN", "ANDA", "AOA", "AOC", "APA", "APF", "APM", "ARO", "ASC", "ASG",
    "ASK", "ASM", "ASO", "ASTRO", "ATC", "ATD", "ATI", "ATN", "ATS", "AVE", "AVM", "AXTEL",
    "BAM", "BASA", "BAT", "BB", "BC", "BCPK", "BCR", "BDI", "BES", "BG", "BGD", "BH", "BHP",
    "BIC", "BIM", "BJ", "BKL", "BKS", "BM", "BMC", "BME", "BMG", "BN", "BOG", "BRISA", "BSH",
    "BSM", "BT", "BTS", "BW", "BWW", "BX", "BYP", "BYU", "C.C.T.19DST0083F", "C.P.", "C.S.U",
    "C.S.U.", "CA", "CAD", "CAMSA", "CAP", "CAR", "CARD", "CAS", "CAV", "CBA", "CBS", "CCCH",
    "CCM", "CCN", "CCS", "CCU", "CDC", "CDG", "CDH", "CDI", "CDM", "CDO", "CDR", "CEC",
    "CEDES", "CEI", "CEM", "CER", "CETEC", "CEV", "CG", "CH", "CHN", "CI", "CIAP", "CIC",
    "CID", "CIDEB", "CIDEP", "CIE", "CIETT", "CIMA", "CIP", "CIS", "CL", "CLC", "CME", "CMF",
    "CMS", "CMX", "CNCI", "CNH", "CNSF", "COE", "COVID", "CP", "CPE", "CPI", "CPKC", "CPKCR",
    "CPL", "CPM", "CPPS", "CR", "CRA", "CRGS", "CS", "CSC", "CSE", "CSI", "CSM", "CUM",
    "CUS", "CVA", "CWC", "CWE", "DAM", "DANA", "DAP", "DBG", "DCA", "DCM", "DDA", "DDM",
    "DEA", "DEC", "DG", "DGI", "DGM", "DH", "DHK", "DID", "DJ", "DLG", "DLI", "DM", "DML",
    "DMT", "DRL", "DS", "DSI", "DSV", "DTF", "DUM", "DX", "DYA", "EAM", "EBD", "EC", "ECG",
    "EEM", "EEUU", "EG", "EHS", "EIC", "EJ", "EMA", "EMI", "EMS", "ENAI", "EP", "EPC", "EPL",
    "EQ", "EQU", "ES04710", "ES05577", "ES07096", "ES07485", "ES08877", "ESG", "ETN", "EXX",
    "EYP", "EZ", "EZI", "FA", "FAMA", "FARQ", "FCQ", "FF", "FG", "FGJNL", "FH", "FIME", "FL",
    "FLN", "FLY", "FMCM", "FMVZ", "FR", "FRA", "FRISA", "FSSPX", "FUD", "FX", "FYR", "G.C.",
    "G.I.", "GA", "GAO", "GAP", "GAR", "GB", "GC", "GDC", "GDD", "GDL", "GEN", "GEO", "GES",
    "GFS", "GGI", "GH", "GHASE", "GHG", "GIA", "GIF", "GJC", "GLDS", "GLI", "GLM", "GLR",
    "GMB", "GMM", "GMX", "GNP", "GO", "GPF", "GR", "GRG", "GRM", "GRUMA", "GSA", "GSI",
    "GSL", "GSO", "GT", "GT+", "GTCX", "GTM", "GTN", "GUM", "GVT", "GW", "GXO", "GYA", "GYR",
    "GZP", "HB", "HBS", "HCB", "HCG", "HEMSA", "HFZ", "HGO", "HGZMF", "HIG", "HIR", "HND",
    "HOB", "HRG", "HSC", "HSRL", "HVM", "HVR", "HYA", "IA", "IBP", "IBS", "ICM", "ICU",
    "IEC", "IGA", "IIQ", "IM", "IMF", "IMI", "INP", "IP", "IPA", "IPADE", "IPG", "IQ", "IQS",
    "ISA", "ISE", "ISI", "ISL", "ITASA", "IZY", "J.A.", "J.J.", "JAP", "JAV", "JB", "JCC",
    "JCI", "JD", "JFA", "JFZ", "JHG", "JHK", "JIR", "JIT", "JK", "JL", "JLA", "JLB", "JLC",
    "JP", "JRD", "JV", "JW", "K+S", "KAM", "KB", "KE", "KET", "KF", "KG", "KKO", "KKSP",
    "KOD", "KOI", "KP", "KSG", "KW", "KYN", "LAB", "LBD", "LBS", "LC", "LCI", "LDI", "LDN",
    "LDR", "LEA", "LED", "LEN", "LGS", "LGZ", "LMM", "LOP", "LPI", "LPM", "LR", "LS", "LSC",
    "LT", "LUX", "LVE", "LVT", "LY", "LYR", "LYX", "M.A.", "MAG", "MAM", "MARCO", "MBC",
    "MBM", "MBPH", "MCD", "MCR", "MD", "MDX", "MDY", "MEI", "MGM", "MH", "MJ", "MJL", "MK",
    "MKDC", "MKT", "MLP", "MM", "MMA", "MMM", "MNA", "MO", "MOMA", "MOR", "MPI", "MPM",
    "MQL", "MRM", "MSI", "MSNC", "MT", "MTC", "MTD", "MTM", "MTP", "MV", "MVA", "MVC", "MY",
    "MYA", "MYD", "MYM", "N.L", "NAD", "NASA", "NC", "NDT", "NEF", "NGK", "NH", "NHC", "NIU",
    "NOG", "NOVA", "NOX", "NP", "NPI", "NRM", "NT", "NUTEC", "NY", "NYC", "OAT", "OB", "OCA",
    "ODA", "ODS", "OE", "OEM", "OES", "OG", "OM", "OMA", "OMG", "ONE", "OSR", "P.P.", "PCN",
    "PCS", "PCV", "PDC", "PEI", "PEM", "PFS", "PG", "PGB", "PHK", "PIASA", "PIM", "PJENL",
    "PJF", "PJNL", "PMC", "PMM", "PMS", "PNT", "PO", "PP", "PPGMX", "PS", "PSC", "PTAR",
    "PTM", "PWR", "PYME", "PYOSA", "QFS", "QIN", "QPM", "QYE", "R.L", "RAC", "RAM", "RCA",
    "RCH", "RCM", "RCO", "RCP", "RCR", "RCV", "RDC", "RDI", "RDT", "REA", "REG", "RF", "RGC",
    "RIC", "RIMSA", "RK", "RLS", "RMG", "RMS", "ROMA", "ROW", "RP", "RPM", "RRQB", "RRT",
    "RS", "RSM", "RTE", "RV", "RVG", "RX", "S.E.R", "S.F.P", "SAE", "SAF", "SAG", "SAM",
    "SAR", "SAS", "SAZ", "SBG", "SCA", "SCP", "SCYF", "SEG", "SEMSA", "SEMTY", "SFE", "SFO",
    "SG", "SGI", "SH", "SHI", "SHN", "SIC", "SICAE", "SIE", "SIM", "SIMA", "SIO", "SISSA",
    "SIT", "SJ", "SKF", "SL", "SLS", "SM", "SMBC", "SMP", "SOA", "SOE", "SPC", "SPF", "SPM",
    "SPS", "SPV", "SR", "SSPM", "SSPV", "SST", "STE", "STI", "STIVA", "STK", "STU", "SYR",
    "SYS", "SÜD", "T.O.P.", "T.V.", "TAE", "TAF", "TBS", "TBT", "TCH", "TD", "TDG", "TDI",
    "TDR", "TEA+", "TECSA", "TEL", "TES", "TFO", "TG", "TH", "TI", "TKD", "TKP", "TL", "TLA",
    "TLM", "TLR", "TM", "TME", "TMP", "TMR", "TMS", "TOP", "TPA", "TPC", "TPS", "TQ", "TRMX",
    "TSC", "TSH", "TSI", "TSN", "TTQ", "TUM", "TVC", "TVH", "TVM", "TYG", "TÜV", "UAD",
    "UMI", "UMO", "UMT", "UP", "UPG", "US", "USAER", "USG", "USP", "UU", "UV", "VAO", "VBC",
    "VC", "VEA", "VEP", "VG", "VHS", "VISA", "VN", "VUE", "VYR", "WA", "WB", "WC", "WDM",
    "WEG", "WHY", "WIA", "WKS", "WO", "WTC", "XDC", "XE", "XI", "XIII", "XVI", "XVIII", "XX",
    "XX!", "XXIII", "XXV", "XY", "YGA", "YIB", "YSM", "ZAZ", "ZF", "ZOE", "ZU",
    # quinta tanda
    "HM", "MAC", "RM", "SCC", "UNEME", "ACS", "BYD", "CECAM", "CEN", "CEU", "CODE", "EDEC",
    "HD", "HP", "IOS", "JG", "JJ", "KC", "MF", "PCM", "PGJ", "SB", "XO", "CAI",
    # cuarta tanda
    "JM", "LM", "MR", "SADM", "UMM", "AG", "ERRE", "ICET", "RC", "TYM", "ADN", "JC", "VIP",
    "CM", "EMME", "GILSA", "GNV", "HG", "IZA", "SSNL", "AIM", "CROC", "FM", "FNSI",
    # tercera tanda
    "NAR", "UDEM", "ENC", "ORG", "CED", "PAL", "ALA", "LP", "NL", "MTY", "ABP", "GE", "JT",
    # segunda tanda, de la revisión una por una en el panel
    "UAC", "GM", "CB", "CSU", "SNTE", "CETIS", "GS", "SUD", "AAA", "DNA", "FC", "S.A", "TV",
    "ATR", "CONALEP", "CTM", "EMMSA", "FINSA", "HC", "ITL", "LTH", "MS", "MX", "ODM",
    "RR", "TRP", "UANE", "UJED", "UMAA", "UNID", "A.P.I.N.", "AA", "ABM", "ADL", "ADM",
    "ADOSA", "ALILA", "ARAF", "ATM", "AVL", "BARF", "BBQ", "BCD", "BCM", "BOC",
    "BPS", "BS", "C.B.T.A.", "C.V", "CAPT", "CBC", "CBH", "CBTA", "CDE",
    "CECAP", "CECATI", "CEMI", "CENDI", "CEO", "CIAC", "CIDT", "CIMEC", "CINSA", "CIVET",
    "CN", "CNC", "COCEEEPA", "COECYT", "COGA", "COMIMSA", "CSN", "CSR", "CT", "CTN",
    "DASA", "DAZ", "DILL", "DSJ", "DSM", "DT", "DYLSA", "EA", "EBDI", "EIYSE",
    "ESMED", "ESSEX", "FCA", "FEM", "GHSP", "GI", "GNC", "GP", "GUECSA", "GWM",
    "HDI", "HFL", "HQ", "HR", "IAC", "IBLC", "ICR", "IDEHSA", "IESEC", "IESIZ",
    "IFM", "IMES", "IMPAC", "ING", "ISAE", "ISISA", "ISMA", "ISS", "ISSTE", "IT", "J.C.",
    "JAC", "JR", "JS", "LCD", "LG", "M.F.C.", "M.G.", "MEX", "MJB", "ML", "MQ",
    "MSA", "MVP", "N.L.", "NDIAC", "NG", "OC", "OCP", "OMNIA", "OTR", "OV", "PC",
    "PEPI", "PFP", "PGJE", "PHOR", "PICS", "PMW", "PRONNIF", "PVC", "QAHWA", "QX",
    "RBJ", "RCG", "REYSI", "RG", "RGM", "RH", "RHI", "RL", "RT", "S.C.L.", "S.O.S.", "SDS",
    "SEAT", "SEMEFO", "SIBSA", "SNTSA", "SNTSS", "SOFEN", "STAM", "TAD", "TAP",
    "TEPSA", "TLE", "TNT", "TRC", "TSM", "UAAAN", "UFI", "UNEA", "UNILAM", "UNIVAS", "UPL",
    "UTEST", "UTT", "UVM", "VF", "VMV", "XCF", "XV", "YMCA",
    # séptima tanda: iniciales con punto (la corrección las volvía "JV") y marcas
    # que solo existen en mayúsculas
    "AHMSA", "IHOP", "J.V.",
    # octava tanda: siglas de universidades, comisiones y marcas que salieron
    # en la caja de mayúsculas del panel
    "ARPE", "ATMR", "AZ", "B.C.", "BDH", "BF", "BRP", "C.F.E", "CCC", "CEART", "CESPM",
    "CESPT", "CU", "CUU", "ESL", "FEX", "GRN", "HMO", "HV", "IMARC", "ITSON", "OASA",
    "R.L.", "TJ", "UABC", "UACJ", "UAT", "UGRS", "YZA",
    # novena tanda: lo que seguía saliendo en las dos cajas del panel; lo corto
    # y sin parecido a palabra se queda en mayúsculas
    ".A.C", "A.M.A.", "AAME", "AAT", "ABACO", "ABCA", "ABR", "ABTS", "ACUA", "AD", "ADC",
    "ADI", "ADO", "AE", "AEDI", "AEP", "AFI", "AFN", "AFX", "AGAPI", "AGL", "AIE", "AIS",
    "AKA", "AKY", "ALL", "ALTUM", "AMC", "AMM.CO", "AMMCO", "ANSA", "API", "APT", "APU",
    "ARA", "ARC", "ARDIN", "ARM", "ARTSA", "ASB", "ASEBC", "ASEM", "ATASA", "ATISA", "AU",
    "AUMA", "AUS", "AVC", "AVIT", "AXPE", "B.B.Q", "B.C", "B.I.", "BAE", "BALO", "BATSA",
    "BBB", "BCN", "BCS", "BD", "BI", "BII", "BJAM", "BJC", "BJM", "BJO", "BLT", "BMP",
    "BNB", "BOE", "BOH", "BOL", "BORM", "BREG", "BROX", "BSC", "BSI", "BTI", "BVI", "BVP",
    "BWI", "C&SI", "C.A.P.P.I.", "C.C.", "C.E.M.Q.", "C.N.O.P.", "C.P:", "C.R.",
    "C.R.E.E.", "C.R.E.I", "C.T.M.", "CAAPS", "CADER", "CAFV", "CAIC", "CAIPE", "CALP",
    "CAMUR", "CAPEP", "CBM", "CCIE", "CCSI", "CD", "CD.", "CDA", "CDHI", "CEB", "CECAN",
    "CECEM", "CECSO", "CECUT", "CEDIF", "CEJUM", "CEMUT", "CEPIE", "CESIT", "CESPE",
    "CESSA", "CET", "CETTO", "CETYS", "CEUNI", "CEUNO", "CEWS", "CF", "CIAD", "CIB",
    "CICAN", "CIDEC", "CIDUE", "CIEF", "CIFAC", "CIJ", "CIM", "CIRD", "CITV", "CIVS",
    "CIX", "CJS", "CK", "CLEM", "CMB", "CMG", "CMI", "CMIC", "CNA", "CNN", "CO.", "COBAO",
    "CODET", "COEL", "COES", "COFAT", "COI", "COITA", "COM", "COVIA", "COX", "CQI",
    "CREAD", "CRI", "CRODE", "CRU", "CSA", "CSON", "CST", "CTS", "CTUM", "CUES", "CUME",
    "CUVE", "CV.", "CVG", "CYA", "CYSIT", "D'PAUL", "D.A.R.E", "D.J.I.S.C.", "DAHER",
    "DASHA", "DAX", "DC", "DCH", "DCN", "DDAM", "DDR", "DEGA", "DELSA", "DESOM", "DF",
    "DGCFT", "DI", "DIBA", "DIS", "DJO", "DMC", "DOAL", "DOC", "DPI", "DTR", "D´PAUL",
    "E.E.U.U.", "E.P.", "EBEN", "ECBER", "ECI", "ECO", "EDS", "EKT", "ELIM", "EM", "EMDEP",
    "EME", "EMWA", "EMY", "EMYS", "ENA", "EORM", "EOUMN", "EPS", "ERS", "ESAV", "ESJ",
    "ESON", "EST", "ETM", "EUA", "EV", "EVCO", "EVO", "EYS", "EYSA", "EZER", "F.N.S.I.",
    "FAC", "FAM", "FANAL", "FANE", "FCCF", "FCH", "FCQI", "FDM", "FEBRA", "FEIM", "FEMAP",
    "FGA", "FGE", "FGJE", "FIH", "FIMSA", "FIT", "FLO", "FMI", "FMX", "FOXXX", "FRACC.",
    "FSTSE", "FTA", "FYPSA", "FYSA", "GABAL", "GAC", "GAFF", "GAREN", "GASCO", "GCC",
    "GECE", "GER", "GG", "GHC", "GIL", "GIMSA", "GJV", "GKN", "GL", "GOCOZ", "GPA", "GPE",
    "GPS", "GSM", "GTO", "GUB", "GUERO", "HDZ", "HE", "HEJSA", "HERLO", "HESC", "HGOMF",
    "HGPMF", "HHI", "HHR", "HIES", "HIMES", "HK", "HLB", "HNT", "HOMMI", "HOORO", "HPS",
    "HRP", "HS", "HT", "HUX", "I.A.", "I.A.P", "IAASE", "IADA", "IAN", "IB", "IBK", "ICB",
    "ICBC", "ICCS", "ICES", "ICEST", "ICL", "ICSA", "ICT", "ID", "IDEC", "IDU", "IEA",
    "IEBO", "IEBSA", "IECA", "IEM", "IGB", "IGSS", "IIDE", "IIES", "IIMSA", "IIS", "IIT",
    "IK", "IMDET", "IMER", "IMMM", "IMMS", "INA", "INAM", "INBE", "INC.", "INEB", "INECC",
    "INEDI", "INGCO", "INIDE", "INM", "INN", "INT", "ION", "IPCO.", "IPS", "IPSUM", "IQOR",
    "IRC", "IRNE", "ISAD", "ISH", "ISIMA", "ITAES", "ITAMA", "ITCC", "ITH", "ITSA",
    "ITSMZ", "ITT", "IUX", "IVANO", "IZI", "J.N.", "JA", "JAD", "JAM", "JAS", "JFE", "JHS",
    "JMAS", "JOLI", "JOY", "JPJ", "JPP", "JUDCO", "JUFRA", "JYM", "KATAI", "KIN", "KLM",
    "KN", "KOBBI", "KOSHY", "KPMG", "KR", "KRL", "KRS", "KST", "KY", "KYM", "LAM", "LAPAS",
    "LARA'S", "LASSA", "LAT", "LCWIL", "LDS", "LEC", "LGA", "LGO", "LH", "LI", "LIC.",
    "LISAN", "LIV", "LLASA", "LMI", "LMT", "LNT", "LO", "LOF", "LOLAS", "LOREM", "LOV",
    "LOYA", "LQ", "LSDD", "LU", "LUMI", "LYPRO", "MA", "MA.", "MADV", "MAFRA", "MAGUL",
    "MAGÓN", "MAT", "MAYCO", "MAYRE", "MB", "MB&A", "MBG", "MC.", "MCI", "MCP", "MCS",
    "MDD", "MDE", "MDF", "MDS", "MEAPO", "MEM", "MERCO", "METL", "MGB", "MIXUP", "MJR",
    "MKS", "MMCC", "MMCD", "MMSG", "MNES", "MOM'S", "MOY", "MPA", "MPH", "MPS", "MQC",
    "MR.", "MRD", "MRK", "MRTC", "MSC", "MSM", "MSO", "MSST", "MTZ.", "MUA", "MVS", "MVZ",
    "MWC", "MXL", "MXLI", "MXOE", "MXS", "NA", "NABEL", "NAP", "NAS", "NASE", "NCH", "NCI",
    "NEWEN", "NF", "NHI", "NIASA", "NLD", "NLM", "NN", "NOÉ", "NSG", "NUM.", "NUT.",
    "NUVU", "NW", "NYR", "OCC", "OCID", "OCOS", "ODEM", "ODENT", "ODU", "OGAZ", "OH",
    "OIM", "OLB", "OLD", "OMU", "OP", "OPA", "ORBEX", "ORICA", "OSI", "OSP", "OSV", "OTAY",
    "OTEZ", "PACAR", "PAF", "PAKAL", "PAM", "PAMSA", "PATSA", "PAVSA", "PCE", "PCH", "PDS",
    "PEC", "PEDSA", "PEKES", "PEMM", "PEN", "PEST", "PET", "PETS", "PI", "PIBO", "PIMS",
    "PIP", "PJBC", "PJI", "PKC", "PL", "PL.", "PLD", "PLR", "PNM", "POMET", "POWIZ", "PPA",
    "PPE", "PPG", "PROIN", "PSN", "PSX", "PTR", "PV", "PVFI", "PVIF", "PWC", "PXM", "QROO",
    "QUIKE", "R.C", "R.C.", "R.S", "R.S.", "R.V.", "RACSA", "RAN", "RB", "RBC", "RCB",
    "RENAP", "REV", "REX", "RGTO.", "RHD", "RHT", "RIVI", "RL.", "RMH", "RN", "ROZCH",
    "RSI", "S.A..", "S.A.B", "S.C", "S.I.", "S.L.", "S.O.P.", "S.P.A.", "SABC", "SACV.",
    "SADI", "SAPAM", "SARH", "SBC", "SBL", "SCH", "SCLC", "SCX", "SDG", "SDL",
    "SDN", "SEC", "SEDEM", "SEECH", "SEI", "SEJAP", "SEM", "SENSA", "SEUAT", "SFH",
    "SHENY", "SIDUR", "SIIL", "SILZA", "SISAA", "SITT", "SJHT", "SLRC", "SMC", "SMI",
    "SMK", "SMTC", "SOGO", "SOI", "SPAYT", "SPK", "SPR", "SQ", "SSA", "STAUS", "STIX",
    "STT", "SUCUM", "T.G.I.", "TAA", "TADI", "TAES", "TAG", "TAI", "TAO", "TAR", "TAZ",
    "TBC", "TBJ", "TC", "TCD", "TCL", "TCS", "TCT", "TDE", "TDM", "TECUN", "TEE", "TEK",
    "TF", "TFM", "TFW", "TGI", "TGM", "TIJ", "TILE", "TK", "TKR", "TKT", "TLC", "TMM",
    "TMMBC", "TN", "TNL", "TOLSÀ", "TOMZA", "TOTEC", "TOY", "TPV", "TRN", "TRW", "TSE",
    "TSJE", "TUTYS", "U.A.B.C.S", "U.G.R.S.", "U.H.", "U.M.F.N", "UABJO", "UCAN", "UDAH",
    "UDC", "UDM", "UDS", "UEEP", "UES", "UFM", "UHM", "UIS.", "UMAN", "UMR", "UNACH",
    "UNCOS", "UNERA", "UNT", "UNUS", "UP.", "UPBC", "UPM", "UPN", "URBI", "URN", "URSA",
    "UT", "UTC", "UTCJ", "UTH", "UTRGV", "UTTN", "UVG", "VET", "VH", "VIA", "VIGIA",
    "VIOP", "VIPAL", "VIRI", "VIS", "VITTA", "VIV", "VIVRI", "VK", "VP", "VR", "VS", "VSH",
    "VSM", "VW&MAN", "VYO", "WDF", "XB", "XEDP", "XERSA", "XHAHU", "XHCDH", "XIV", "XIX",
    "YAZ", "YI", "YM", "YMAR", "YULI", "Z'CRUZ", "ZNAK", "ZOAR", "ZUART",
    # décima tanda: ya con el país entero escaneado. Siglas de universidades,
    # colegios, organismos y códigos que nunca aparecen escritos como palabra
    "#FNP", "++KUH", ".AA", "19ºN", "20°N", "52’S", "5•C", "87°W", "A&A", "A&B", "A&C",
    "A&G", "A&M", "A&R", "A+A", "A+B", "A+D", "A.A.", "A.F.", "A.F.X", "A.I.P", "A.L.MA.",
    "A.M.", "A.P.B.", "A.P.S", "A.R", "A.T.J", "A.T.S.J.I.", "A.Y.U.D.A.", "AAAG", "AAFY",
    "AAK", "AARCO", "AARSE", "AAS", "ABAO", "ABCD", "ABEO", "ABESA", "ABG", "ABH", "ABLOY",
    "ABNP", "ABO", "ABTC", "ABV", "ACALA", "ACAMA", "ACANE", "ACAP", "ACAPA", "ACASA",
    "ACBA", "ACCO", "ACCRE", "ACD", "ACDEN", "ACEMO", "ACF", "ACIA", "ACIM", "ACIR",
    "ACIT", "ACIUM", "ACO", "ACOB", "ACORA", "ACP", "ACPS", "ACQUA", "ACREC", "ACRI",
    "ACSA", "ACY", "ADASA", "ADB", "ADDOK", "ADEA", "ADEC", "ADET", "ADEVI", "ADFOR",
    "ADG", "ADGI", "ADINE", "ADISA", "ADISG", "ADJ", "ADMEX", "ADNR", "ADO.", "ADR",
    "ADSA", "ADSC", "ADT", "ADYS", "AEA", "AEDA", "AEF", "AEG", "AEMCO", "AEMSA", "AEPI",
    "AES", "AESS", "AFAC", "AFAD", "AFAPE", "AFASA", "AFEN", "AFESA", "AFF", "AFM", "AFO",
    "AFOSA", "AGACE", "AGASA", "AGAZY", "AGC", "AGCO", "AGD", "AGDV", "AGER", "AGLPQ",
    "AGMON", "AGR", "AGSCE", "AGV", "AH", "AH&C", "AHA", "AHC", "AHF", "AHM", "AHR",
    "AHYG", "AIAC", "AIC", "AICO", "AICOM", "AIFCF", "AIFEL", "AIFOS", "AIHS", "AIO",
    "AIP", "AIPM", "AISI", "AIVAC", "AJ", "AJC", "AJG", "AJLA", "AJR", "AJUA!", "AKAR",
    "AKF", "AKR", "AKS", "AKSI", "AKSYS", "AKTEM", "ALBEA", "ALCAM", "ALCAR", "ALDAN",
    "ALED", "ALFAS", "ALFO", "ALG", "ALHMA", "ALIAH", "ALIÉR", "ALKA", "ALME", "ALMER",
    "ALOE", "ALOFA", "ALOG", "ALPI", "ALPRO", "ALRO", "ALSO", "ALTAN", "ALTEC", "ALTEX",
    "ALUKO", "ALUSA", "ALVE", "ALVEG", "ALVI", "AMANC", "AMAV", "AMBER", "AMCAA", "AMCCI",
    "AMCO", "AMDA", "AMDM", "AMDS", "AMECH", "AMEE", "AMEQ", "AMES", "AMESP", "AMEU",
    "AMF", "AMFEM", "AMG", "AMHOS", "AMICO", "AMID", "AMIME", "AMK", "AMMJE", "AMN",
    "AMORA", "AMORC", "AMPAC", "AMPAG", "AMPI", "AMPRE", "AMQ", "AMS", "AMSA", "AMT",
    "AMVER", "AMX", "ANAM", "ANAPI", "ANB", "ANCAF", "ANCAM", "ANCO", "ANDIS", "ANEM",
    "ANEU", "ANGIO", "ANIQ", "ANM", "ANODA", "ANPE", "ANRA", "ANRO", "ANSAL", "ANTAR",
    "ANTRA", "ANUAR", "AO", "AOBS", "AOMEI", "AON", "APAC", "APAIF", "APAM", "APAS",
    "APAST", "APCO", "APE", "APEI", "APFA", "APG", "API.", "APLQ", "APNA", "APOST",
    "APPRA", "APQ", "APS", "APTC", "APV", "APYS", "AQ", "AQUAA", "AQW", "ARBE", "ARBR",
    "ARCI", "ARCUS", "ARCØ", "AREON", "ARERO", "ARG", "ARGU", "ARGUI", "ARH", "ARIC",
    "ARIZ", "ARJ", "ARJI", "ARKZ", "ARLU", "ARMUS", "ARN", "AROL", "ARPLA", "ARPSI",
    "ARSI", "ARSO", "ARVA", "ARYMA", "ARYSA", "ASBIS", "ASD", "ASESA", "ASF", "ASFA",
    "ASFE", "ASH", "ASIC", "ASIM", "ASIST", "ASIT", "ASMO", "ASMX", "ASPAM", "ASPEL",
    "ASPI", "ASPID", "ASSA", "ASSCA", "ASSIC", "ASUR", "ASURE", "ASYME", "ATAH", "ATAK",
    "ATB", "ATBA", "ATBEL", "ATDAC", "ATG", "ATIN", "ATLIC", "ATRM", "ATSA", "ATSEM",
    "ATSI", "ATTE.", "ATW", "ATZ", "ATZAN", "AUGEN", "AULEX", "AUR", "AURIA", "AUSA", "AV",
    "AV.", "AVANI", "AVBA", "AVI", "AVU", "AVYNA", "AVYT", "AWASA", "AWL", "AXING",
    "AXORI", "AXT", "AYM", "AYP", "AZALE", "AZC", "AZP", "AZYCO", "B+B", "B.C.S", "B.C.S.",
    "B.D.", "B.E.", "B.F.G.", "B.I.M.", "B.P.M.", "B.U.A.P.", "BA", "BACE", "BACI",
    "BADRA", "BAIC", "BAKE", "BAKÉA", "BALBI", "BAM.", "BAMX", "BAR.", "BAREK", "BASF",
    "BATZ", "BAUCE", "BAV", "BAVER", "BAW", "BAYON", "BBC", "BBJ", "BBMEX", "BBR", "BBRAU",
    "BBT", "BCA", "BCBR", "BCI", "BCL", "BCO.", "BCPE", "BCU", "BDA", "BDM", "BDN", "BDO",
    "BDR", "BDUP", "BE", "BEA", "BEAST", "BEB", "BEBOX", "BEGSU", "BEK", "BELCA", "BEMM",
    "BENM", "BENV", "BEPSA", "BERS", "BETI", "BETOS", "BEULO", "BFI", "BFNM", "BFO", "BGH",
    "BGL", "BGR", "BGV", "BGYM", "BHGE", "BHR", "BHTC", "BIAM", "BIASA", "BICIX", "BIERI",
    "BIKOS", "BIMBO.", "BIMCA", "BIMMY", "BINE", "BINI", "BISHO", "BISSU", "BITAL", "BIU",
    "BJJ", "BJX", "BK", "BKA", "BKG", "BKW", "BL", "BLM", "BLUP", "BMA", "BMB", "BMEX",
    "BML", "BMM", "BMSA", "BMT", "BMX", "BNC", "BNL", "BOBST", "BOCCA", "BODE", "BODI",
    "BODON", "BOGE", "BOHN", "BOJ", "BOJAI", "BOMA", "BOOTY", "BPACK", "BPI", "BPO", "BQ",
    "BQI", "BR", "BRALO", "BRAME", "BRC", "BRIYO", "BRN", "BRR", "BRUCI", "BSD", "BSE",
    "BSG", "BSN", "BSR", "BTA", "BTC", "BTD", "BTEC", "BTG", "BTIS", "BTK", "BTL", "BTOB",
    "BTQ", "BTVMX", "BUAP", "BUBA'S", "BUBAS", "BUCIO", "BUDIP", "BUELA", "BUFO", "BULLD",
    "BULLO", "BUME", "BUNKR", "BURY", "BUSA", "BUTIK", "BUVE", "BV", "BVC", "BWS", "BXNG",
    "BY", "BY:EL", "C.A.", "C.A.A.P.S.", "C.A.B.A", "C.A.C.", "C.A.D.I.", "C.A.E.P.M.",
    "C.A.I.A.", "C.A.I.C", "C.A.M", "C.A.M.", "C.A.R.A.", "C.A.V", "C.B.", "C.B.T",
    "C.B.T.", "C.B.T.I.S", "C.B.T.I.S.", "C.C.C.", "C.C.E.", "C.C.T.", "C.C.U.", "C.D",
    "C.D.", "C.D.C.", "C.D.I", "C.E.A.A.", "C.E.B.", "C.E.B.A.", "C.E.B.I", "C.E.D.E",
    "C.E.I", "C.E.L.", "C.E.M", "C.E.M.A.", "C.E.N.D.I.", "C.E.P.I.", "C.E.R.A.", "C.H.",
    "C.I.J.P.", "C.I.M", "C.I.N.E.", "C.I.V.I", "C.J", "C.M", "C.M.F.", "C.N.O.P",
    "C.N.P.R.", "C.O.B.A.O.", "C.O.E", "C.P.A", "C.P.CH.", "C.P.E.I.", "C.P.G.", "C.R.E.N",
    "C.S", "C.S.", "C.T", "C.T.", "C.T.M", "C.T.SN.", "C.U.", "C.U.C.E.I.", "C.U.N.A.S",
    "C.U.P.A.C.", "C.V..", "C.V...", "CAAC", "CAACS", "CAAD", "CAADI", "CAALE", "CAAM",
    "CAAMM", "CAASA", "CAAV", "CABHE", "CABI", "CACDI", "CACE", "CACEI", "CACER", "CACI",
    "CACSA", "CADAC", "CADE", "CADEM", "CADEN", "CADHU", "CADIJ", "CADTM", "CADU", "CAEB",
    "CAED", "CAEFA", "CAEL", "CAEQ", "CAESE", "CAET", "CAETI", "CAEV", "CAFCE", "CAFF",
    "CAFI", "CAFRI", "CAFÍN", "CAHSA", "CAID", "CAIF", "CAIN", "CAIP", "CAIS", "CAISA",
    "CAIVF", "CAMAT", "CAMDI", "CAMH", "CAMMI", "CAMNE", "CAMNE:", "CAMSO", "CAMYR",
    "CANAH", "CANI", "CAO", "CAOSA", "CAP.", "CAPAC", "CAPAM", "CAPAY", "CAPCI", "CAPCO",
    "CAPEM", "CAPET", "CAPOR", "CAPP", "CAPSI", "CAPU", "CAPZA", "CARAM", "CARBA", "CARC",
    "CAREF", "CARF", "CARSA", "CATCI", "CATEM", "CATEP", "CATIC", "CATRA", "CATSA", "CAVI",
    "CAX", "CAXA", "CAYAO", "CAYEE", "CAYET", "CBAJ", "CBCH", "CBL", "CBR", "CBT", "CBT.",
    "CBTAN", "CBTEF", "CBTF", "CBW", "CC", "CC.", "CCAP", "CCB", "CCDU", "CCF", "CCG",
    "CCHQ", "CCI", "CCIL", "CCIMA", "CCL", "CCLP", "CCLT", "CCMB", "CCMH", "CCMMYT", "CCO",
    "CCP", "CCPG", "CCPM", "CCQ", "CCR", "CCT", "CCUE", "CDAE", "CDAI", "CDB", "CDD",
    "CDER", "CDHEH", "CDIAR", "CDIS", "CDK", "CDMI", "CDMX.", "CDOC", "CDOI", "CDT",
    "CDTI", "CDV", "CDY", "CDYT", "CDZA", "CE", "CE.", "CEAA", "CEAM", "CEAMA", "CEAP",
    "CEAPS", "CEAR", "CEAT", "CEAV", "CEBA", "CEBP", "CECAB", "CECC", "CECDA", "CECH",
    "CECIP", "CECM", "CECMI", "CECOS", "CECYE", "CEDAC", "CEDAE", "CEDAI", "CEDAJ",
    "CEDAT", "CEDEM", "CEDEP", "CEDEX", "CEDH", "CEDHJ", "CEDIC", "CEDIE", "CEDIG",
    "CEDIN", "CEDIQ", "CEDRI", "CEDVA", "CEEI", "CEEX", "CEFAM", "CEFAO", "CEFED", "CEFEO",
    "CEFID", "CEFIM", "CEFOR", "CEGA", "CEGAC", "CEGAG", "CEGAM", "CEGAS", "CEGDO",
    "CEGEM", "CEGOY", "CEGUV", "CEH", "CEIB", "CEICO", "CEIE", "CEIL", "CEILI", "CEIM",
    "CEIN", "CEISA", "CEIV", "CEIX", "CEJUR", "CEK", "CELA", "CELAP", "CELE", "CELES",
    "CELEX", "CELMA", "CELSE", "CEMA", "CEMAR", "CEMC", "CEMCA", "CEMCH", "CEME", "CEMEQ",
    "CEMEY", "CEMIM", "CEMLA", "CEMQ", "CEMRO", "CEMTI", "CEMUS", "CEMYD", "CEN.D.I.",
    "CENAM", "CENDI.", "CENI", "CENID", "CENIX", "CENNI", "CENTA", "CENU", "CEOA", "CEPAC",
    "CEPAJ", "CEPAN", "CEPAV", "CEPE", "CEPEM", "CEPGV", "CEPI", "CEPIA", "CEPLC", "CEPOS",
    "CEPRA", "CEPS", "CERC", "CERCO", "CEREE", "CEREM", "CERER", "CERH", "CERI", "CERIS",
    "CERLA", "CERSS", "CERT", "CERVE", "CESAE", "CESAT", "CESBA", "CESCO", "CESE", "CESES",
    "CESHI", "CESIM", "CESP", "CESS", "CESU", "CESUM", "CESVI", "CESY.", "CETAC", "CETAM",
    "CETCS", "CETE", "CETEA", "CETEX", "CETIN", "CETMA", "CETS", "CETT", "CETUG", "CETUS",
    "CEUC", "CEUG", "CEUHZ", "CEUL", "CEUM", "CEUMH", "CEUQ", "CEVCE", "CEVE", "CEVER",
    "CEVES", "CEVI", "CEY", "CFF", "CFI", "CFIS", "CFN", "CFS", "CFT", "CFV", "CGA",
    "CGARH", "CGE", "CGFIE", "CGM", "CGPE", "CGR", "CGRH", "CGTM", "CGV", "CHABE", "CHADA",
    "CHAGO", "CHG", "CHINT", "CHMS", "CHS", "CHSTR", "CHULI", "CHUM", "CHYC", "CIA.",
    "CIADI", "CIAJ", "CIALA", "CIAM", "CIASA", "CIBA", "CIBEF", "CIBO", "CIBSA", "CICBA",
    "CICC", "CICCJ", "CICD", "CICE", "CICEG", "CICEJ.", "CICER", "CICID", "CICS", "CICSA",
    "CICY", "CID.", "CIDAE", "CIDAM", "CIDC", "CIDE", "CIDI", "CIDOP", "CIDSA", "CIDUR",
    "CIEA", "CIEFD", "CIEG", "CIEM", "CIEP", "CIEPA", "CIES", "CIESA", "CIET", "CIF",
    "CIFES", "CIFO", "CIG", "CIGA", "CIGEB", "CIH", "CIIA", "CIIDE", "CIIDU", "CIJE",
    "CIJU", "CILC", "CILEC", "CILVA", "CIMAR", "CIMED", "CIMEV", "CIMI", "CIMSA", "CINAM",
    "CIOAC", "CIORE", "CIPI", "CIPPC", "CIPSA", "CIPZA", "CIQ", "CIR", "CIRAC", "CIRAF",
    "CIRE", "CIRO'S", "CIRR", "CIRSA", "CISAZ", "CISP", "CITAB", "CITIO", "CITP", "CITRO",
    "CITT", "CIUM", "CIVA", "CIVE", "CIZSA", "CJ", "CJE", "CJM", "CJPF", "CKD", "CKP",
    "CL.", "CLA", "CLAM", "CLAU", "CLEU", "CLF", "CLG", "CLIEM", "CLIN", "CLL", "CLN",
    "CLOE", "CLQ", "CLRH", "CLS", "CLUCH", "CLUP", "CLW", "CLX", "CLYVA", "CMA", "CMAA",
    "CMAF", "CMAP", "CMAS", "CMC", "CMCI", "CMDX", "CMECE", "CMERI", "CMH", "CMJ", "CMM",
    "CMMP", "CMN", "CMNO", "CMNRA", "CMON", "CMP", "CMQ", "CMR", "CMT", "CNCSYR", "CNF",
    "CNG", "CNL", "CNLTG", "CNO", "CNPR", "CNR", "CNS", "CO", "COBAQ", "COBAT", "COCAY",
    "COCEM", "COCHI", "CODI", "CODIC", "COED", "COESA", "COFAA", "COFIP", "COGAM", "COIT",
    "COL.", "COMAR", "COMDE", "COMOH", "CONBE", "CONSA", "COORI", "COPAT", "COPEI",
    "COPEM", "COPEY", "COPI", "COQ", "CORAA", "CORDE", "COREM", "CORET", "COREV", "CORIC",
    "CORPZ", "CORTV", "CORZA", "COSAL", "COSEM", "COSPU", "COTT", "COVI", "COY", "COYME",
    "COYSA", "CPA.", "CPALC", "CPAM", "CPD", "CPG", "CPJ", "CPK", "CPP", "CPQ", "CPRS",
    "CPS", "CPTG", "CPTM", "CPV", "CPW", "CPX", "CQ", "CQB", "CQZE", "CRAIA", "CRALS",
    "CRAM", "CRAMS", "CRAS", "CRC", "CRED", "CREDE", "CREEM", "CREFI", "CREHA", "CRENO",
    "CREP", "CREPS", "CRIAP", "CRIE", "CRIG", "CRIH", "CRIL", "CRIM", "CRIMA", "CRIQ",
    "CRIRH", "CRITH", "CRIVA", "CRM", "CRN", "CROF", "CROM", "CROSA", "CRP", "CRR", "CRRI",
    "CRSL", "CRUM", "CRUPY", "CRV", "CRVD", "CSAI", "CSAP", "CSBI", "CSBP", "CSF", "CSIR",
    "CSIS", "CSJ", "CSK", "CSL", "CSRD", "CSS", "CSW", "CTAM", "CTASE", "CTAY", "CTBR",
    "CTC", "CTCC", "CTDI", "CTECH", "CTEDI", "CTEP", "CTG", "CTI", "CTL.", "CTOS", "CTP",
    "CTPS", "CTQ", "CTR", "CTT", "CUAAD", "CUAED", "CUAM", "CUAS", "CUC", "CUCBA", "CUCC",
    "CUCEA", "CUCEI", "CUCI", "CUCS", "CUD", "CUDA", "CUDEC", "CUDES", "CUGS", "CUGUZ",
    "CUH", "CUHM", "CUIH", "CUIN", "CUJ", "CUL", "CUL.", "CUMCH", "CUMP", "CUN", "CUNB",
    "CUPA", "CUPRO", "CURAE", "CUSA", "CUSAZ", "CUSEN", "CUSI", "CUTAE", "CUVA", "CUVBE",
    "CUÑAU", "CVC", "CVH", "CVJ", "CVL", "CVM", "CVP", "CVQ", "CVR", "CVT", "CVU", "CVV",
    "CW", "CX", "CYAN", "CYC", "CYCCA", "CYCNA", "CYEM", "CYPSA", "CYQBA", "CYS", "CYSCO",
    "CYSIB", "CYVSA", "CYW", "CZ", "CZA", "CZM", "D'SAM", "D.A.", "D.C.", "D.F", "D.F.",
    "D.G", "D.G.P", "D.G.P.O.P.", "D.H.L", "D.H.L.", "D.I.F.", "D.R", "D.U.", "DA", "DAAD",
    "DAC", "DACE", "DACI", "DACMA", "DACSE", "DACZA", "DADUV", "DAE", "DAFI", "DAFNA",
    "DAI", "DAIM", "DAKA", "DALCE", "DALDE", "DALF", "DALFA", "DALVI", "DAMY", "DANKE",
    "DAOZ", "DAPA", "DAPEM", "DAPI", "DAPSA", "DARI", "DASAM", "DASBY", "DASC", "DASHI",
    "DASO", "DASU", "DASUR", "DAT", "DATAR", "DATIL", "DATSA", "DAVI", "DAYA", "DAYMA",
    "DA’LAU", "DB", "DBM", "DBP", "DBW", "DCAM", "DCC", "DCD", "DCEA", "DCF", "DCK",
    "DCNE", "DCS", "DCU", "DDF", "DDH", "DDI", "DEASA", "DECOI", "DECSA", "DECSE", "DECU",
    "DEDIE", "DEFYD", "DEGER", "DEK", "DEKO", "DEKRA", "DELAR", "DELAT", "DELRI", "DEMT",
    "DENNA", "DEPCO", "DERFE", "DERI", "DERSE", "DESEN", "DEUG", "DEVOR", "DFAC", "DFC",
    "DFIZA", "DFK", "DFM", "DGA", "DGADP", "DGAE", "DGAF", "DGDC", "DGECI", "DGEE",
    "DGEPE", "DGES", "DGETA", "DGETI", "DGH", "DGIS", "DGN", "DGOC", "DGOSE", "DGP",
    "DGPAS", "DGPU", "DGRI", "DGRT", "DGSA", "DGSE", "DGSEI", "DGSO", "DGTI", "DGTIC",
    "DHAL", "DHAP", "DHCI", "DHI", "DHP", "DI.ES", "DIAC", "DIART", "DIASA", "DIAVA",
    "DIBAL", "DIBSA", "DICA", "DICAM", "DICEA", "DICIS", "DICMA", "DICS", "DIDA", "DIDAI",
    "DIF.", "DIFAL", "DIFAM", "DIFEM", "DIFH", "DIKEN", "DILCO", "DIMAK", "DIMAR", "DIME",
    "DIMEI", "DIMEX", "DIMUX", "DINC", "DINSI", "DIPA", "DIPAY", "DISA", "DISAM", "DISAN",
    "DISMA", "DISO", "DITEH", "DITSA", "DIVET", "DJI", "DJM", "DKIDS", "DKR", "DL", "DLC",
    "DLK", "DLP", "DLPRLS", "DLR", "DLT", "DLV", "DMA", "DMD", "DMG", "DMI", "DMIA", "DMM",
    "DMOS", "DMS", "DMV", "DMX", "DN", "DNL", "DNMEX", "DO", "DOCA", "DOCC", "DOG'Z",
    "DOMAY", "DOMM", "DOMVZ&", "DOP", "DORYS", "DOW", "DOWA", "DP", "DPN", "DPR", "DQ",
    "DR", "DR.", "DRA.", "DRAI", "DRD", "DRGT", "DRMA", "DRP", "DRSE", "DRT", "DSA", "DSC",
    "DSD", "DSG", "DSPME", "DSR", "DSW", "DSY", "DTC", "DTD", "DTDF", "DTI", "DTM", "DTP",
    "DTTO", "DU", "DUALS", "DUCKS", "DUCK`S", "DUCOR", "DULSA", "DUMAC", "DUMM", "DUNO",
    "DUPM", "DURAM", "DUYAS", "DV", "DVA", "DVF", "DVI", "DVMC", "DVMN", "DVMS", "DVQ",
    "DVZ", "DXC", "DXN", "DY", "DYCSA", "DYM", "DYMAX", "DYMS", "DYR", "DZ", "DZL",
    "D´FOX", "D´LUC", "DÜRR", "E&A", "E'S", "E+A", "E+H", "E.B", "E.C", "E.D.A", "E.G.O.",
    "E.J.K.", "E.M.O.C.A", "E.N.E.P.O.", "E.N.L.E.P.", "E.S.", "E.S.T.", "E.S.T.A.",
    "E.S.T.I", "E.S.T.I.C.", "E.S.T.IC.", "E.T.C.", "E.T.I.", "E.Z.", "EAV", "EB", "EBAT",
    "EBAZ", "EBBE", "EBC", "EBICA", "EBISU", "EBOR", "EBPC", "EBS", "EBSA", "EBU", "EBVG",
    "ECAD", "ECAPI", "ECBE", "ECC", "ECCC", "ECCEL", "ECK", "ECM", "ECOIN", "ECOZA",
    "ECPSA", "ECV", "ECYD", "ED", "EDAE", "EDAI", "EDAM", "EDC", "EDCI", "EDECO", "EDENT",
    "EDISA", "EDMAR", "EDPN", "EDUCE", "EDUEM", "EDUKT", "EDVAC", "EDYBE", "EEO", "EES",
    "EESJ", "EF", "EFA", "EFCO", "EFD", "EFESO", "EFHC", "EFISA", "EFN", "EFTEC", "EGA",
    "EGLA", "EGM", "EGOBA", "EGR", "EGSA", "EGYM", "EI", "EIAD", "EIKI", "EIMA", "EIMSA",
    "EIQSA", "EIRDI", "EIRSA", "EITA", "EITEC", "EIUS", "EJO", "EK", "EKH", "EKK", "ELAM",
    "ELARA", "ELAY", "ELB", "ELEA", "ELEIA", "ELIAB", "ELIX", "ELKA", "ELMX", "ELTA",
    "EMC", "EMCA", "EMCCO", "EMCO", "EMD", "EMDA", "EMDIR", "EMELY", "EMESA", "EMET",
    "EMEX.", "EMGET", "EMISA", "EMJ", "EMJAG", "EMKAM", "EMLA", "EMM", "EMMC", "EMMI",
    "EMOMA", "EMPA", "EMUAS", "EMUN", "EMVAL", "EMX", "EMYCO", "EMZ", "ENAC", "ENAM",
    "ENAPI", "ENARM", "ENCAC", "ENCB", "ENCON", "ENDUR", "ENEES", "ENEF", "ENEPY", "ENES",
    "ENKA", "ENKSA", "ENM", "ENMS", "ENOL", "ENR", "ENR.", "ENSEM", "ENSJ", "ENSSO",
    "ENSV", "ENUFI", "EO", "EOHH", "EOLIS", "EPA", "EPALM", "EPAM", "EPEL", "EPG", "EPLT",
    "EPMAC", "EPOEM", "EPTI", "EPUHC", "EQGI", "EQQUS", "EQUS", "EQUSA", "EQUUS", "ER",
    "ERCO", "ERDM", "EREES", "ERETZ", "ERM", "ERT", "ERUM", "ESANS", "ESAY", "ESBA",
    "ESBAO", "ESBE", "ESBIO", "ESBO", "ESBOM", "ESC.", "ESCA", "ESCAI", "ESCAM", "ESCI",
    "ESCOM", "ESCY", "ESDA", "ESEF", "ESEI", "ESEM", "ESET", "ESFA", "ESFE", "ESFIR",
    "ESFM", "ESFRE", "ESFU", "ESGAR", "ESGO", "ESGUA", "ESIA", "ESIAM", "ESIME", "ESISA",
    "ESM", "ESMA", "ESMAR", "ESNAJ", "ESP", "ESTIA", "ESTIC", "ESTOL", "ESU", "ESÚS",
    "ETAC", "ETAL", "ETEN", "ETESA", "ETI", "ETIC", "ETON", "ETP", "ETRAM", "ETS", "ETSA",
    "ETSAN", "ETTA", "ETTS", "ETV", "EUTRI", "EV.", "EVIA", "EVIR", "EVR", "EVS", "EVSA",
    "EX", "EXCIM", "EXCO", "EXIDE", "EXL", "EXXIM", "EXXO", "EXYRE", "EY", "EYC", "EYMSA",
    "EYPO", "EZCO", "EZS", "F.A.M.", "F.A.P.A..", "F.C", "F.C.", "F.I.S.H.", "F.L.", "F.M",
    "F.M.", "F.S.P.E.", "F.T.E.Y.", "FAAB", "FABY", "FADM", "FADU", "FAHO", "FALP",
    "FAMAQ", "FAMEP", "FANUC", "FARF", "FARX", "FASI", "FASTI", "FAW", "FAYD", "FBA",
    "FBAP", "FBO", "FBP", "FBSI", "FBX", "FCAS", "FCAT", "FCAX", "FCBA", "FCE", "FCFM",
    "FCKD", "FCM", "FCMI", "FCN", "FCO.", "FCQO", "FCR", "FCS", "FCX", "FEAI", "FEBAC",
    "FEFV", "FEG", "FEGO", "FELER", "FELLO", "FEMAC", "FEMDO", "FEPAJ", "FERCO", "FERMA",
    "FESC", "FESOL", "FEVA", "FEYAC", "FF.", "FFAI", "FFCC", "FFISA", "FFT", "FGJ",
    "FGJCDMX", "FGJEM", "FGJ_CDMX", "FGL", "FGS", "FGV", "FGX", "FHADI", "FHL", "FHN",
    "FIAMM", "FIANS", "FICG", "FIEX", "FIKA", "FILL", "FIMT", "FINEM", "FIOCH", "FIQ",
    "FIRCO", "FIRSA", "FISPA", "FITMA", "FITSA", "FIUV", "FIXUP", "FJL", "FK", "FLC",
    "FLIX", "FLORI", "FMC", "FMCH", "FMF", "FMM", "FMMSA", "FMO", "FMR", "FMRU", "FMTKD",
    "FMUX", "FN", "FNA", "FND", "FNT", "FOGA", "FONA", "FONY", "FOPA", "FORET", "FORVM",
    "FOTON", "FOTOP", "FOVI", "FPNTI", "FPR", "FPSX", "FPX", "FRAL", "FRATI", "FRD",
    "FRIMO", "FRITS", "FS", "FSG", "FSPM", "FSV", "FT", "FT&HS", "FTDF", "FTP", "FTS",
    "FTX", "FU", "FUCAM", "FUMAQ", "FUMEC", "FURUM", "FUTV", "FV", "FWTC", "FXE", "FXI",
    "FXN", "FYA", "FYCA", "FYMSA", "FYNSA", "FYRE", "F|O", "G.A.", "G.D.F.", "G.G.", "G.I",
    "G.K", "G.M.", "G.P.A.", "G.S", "G.Y.M.", "GAB", "GABSA", "GABY'S", "GAD", "GADI",
    "GAE", "GAEE", "GAF", "GAFFA", "GAID", "GALEX", "GALSA", "GALZA.", "GAM", "GAMRO",
    "GAMU", "GANT", "GANZO", "GAPSA.", "GAPU", "GAQ", "GAQSA", "GARAT", "GARCO", "GARED",
    "GARLT", "GARO", "GASME", "GAV", "GAVA", "GAVM", "GBC", "GBG", "GBM", "GCA", "GCAB",
    "GCDMX", "GCG", "GCJ", "GCM", "GCP", "GCR", "GD", "GDA", "GDF", "GDI", "GDL.", "GDMX",
    "GED", "GEECO", "GEEP", "GEIC", "GEM", "GEMES", "GEMEX", "GEMI", "GEMM", "GEMSA",
    "GEMSI", "GENA", "GEOS", "GEPZA", "GERAT", "GERI", "GERS", "GESE", "GESI", "GESSA",
    "GEST", "GETM", "GF", "GFC", "GFD", "GFI", "GFT", "GGA", "GGD", "GGM", "GGR", "GGT",
    "GHAL", "GHO", "GI.", "GIB", "GIBRA", "GID", "GIDSA", "GIFFA", "GIFRA", "GIG", "GINS",
    "GIPSA", "GIRON", "GISA.", "GISAR.", "GISEL", "GISSA", "GITSA", "GIZ", "GJG", "GJLS",
    "GKC", "GLATT", "GLF", "GLIS", "GLL", "GLS", "GLV", "GMA", "GMAT", "GMD", "GMG", "GMI",
    "GMP", "GMS", "GMUU", "GMV", "GMW", "GNCV", "GNLD", "GNN", "GNODE", "GNS", "GOA",
    "GOAM", "GOAV", "GOBA", "GOBO", "GOE", "GOGA", "GOI", "GOLAM", "GOM", "GOMSA", "GONPI",
    "GOPRI", "GORSA", "GOSEI", "GOTEC", "GOTI", "GOTSA", "GPC", "GPG", "GPL", "GPM", "GPN",
    "GPNA", "GPO.", "GPP", "GPS.", "GPV", "GPY", "GQB", "GRACO", "GRAFE", "GRANÉ", "GRAV",
    "GRAVI", "GRC", "GRCON", "GREIF", "GRESS", "GRIED", "GRISA", "GROB", "GROZ", "GRTC",
    "GRUOP", "GRYM", "GSB", "GSH", "GSS", "GSSOL", "GSV", "GSW", "GTAC", "GTBC", "GTC",
    "GTI", "GTO.", "GTP", "GTS", "GUAEM", "GUDE", "GUILA", "GUSA", "GUSTI", "GUTSA", "GV",
    "GVA", "GVC", "GVI", "GVP", "GVR", "GWC", "GWEP", "GWTC", "GX", "GY", "GYMA", "GYMAN",
    "GYMBB", "GYN", "GYROS", "H+K", "H.C", "H.C.", "H.C.M.", "H.E", "H.E.P", "H.M.A",
    "H.O", "H.S.", "HA", "HACKL", "HAIER", "HAJJ", "HAMUD", "HANNE", "HARGA", "HAVA",
    "HAWC", "HAYSA", "HAZCH", "HBC", "HBG", "HBL", "HBPO", "HBQ", "HBTF", "HCA", "HCL",
    "HCM", "HCMAR", "HCP", "HDE", "HDG", "HDL", "HEALG", "HEBA", "HEKI", "HENM", "HERD",
    "HERGO;", "HERSA", "HERSU", "HESA", "HEYMA", "HF", "HFI", "HGC", "HGI", "HGM", "HGMF",
    "HGO.", "HGP", "HGRMF", "HGS", "HGSMF", "HGSZ", "HGZFM", "HGZMFN", "HGZN", "HH", "HHJ",
    "HHQ", "HIAB", "HID", "HIGIA", "HIIT", "HILTI", "HITSS", "HJB", "HJM", "HJMS", "HL",
    "HLJ", "HLS", "HMC", "HMG", "HMHV", "HMI", "HMII", "HN", "HO", "HOE", "HOFU", "HOH",
    "HOKO", "HOLIC", "HOLOS", "HOMMO", "HPG", "HPI", "HPOP", "HPPS", "HQT.", "HQU", "HRAE",
    "HRC", "HRE", "HRI", "HRO", "HRRB", "HRS.", "HSE", "HSH", "HSI", "HSN", "HSP", "HST",
    "HTD", "HTF", "HTI", "HTMC", "HTR", "HTSJ", "HU", "HUBA", "HUDER", "HUF", "HUGOS",
    "HUSA", "HUSER", "HVGE", "HVH", "HVPE", "HX", "HXQ", "HYCIG", "HYFI", "HYH", "HYJ",
    "HYMCA", "HYV", "HZ", "HÁ", "HÈBO", "HÑATO", "I.A.O.", "I.B.", "I.B.P.", "I.E.S.E",
    "I.G.", "I.L.V", "I.M.P.I.", "I.M.S.S.", "I.N.A.H.", "I.N.P.", "I.N.T.", "I.P.N.",
    "I.T.", "I.T.S.", "I.T.V.O.", "IAAP", "IACNA", "IADEU", "IADSA", "IAI", "IAIP", "IAM",
    "IAMSA", "IAP.", "IAPA", "IAPAD", "IAPSA", "IAS", "IASUR", "IBASA", "IBCA", "IBD",
    "IBECH", "IBES", "IBI", "IBIBA", "IBIM", "IBIME", "IBISO", "IBM", "IBO", "IBOPE",
    "IBSEI", "IBT", "IBU", "IC", "ICACH", "ICAD", "ICAFE", "ICAH", "ICAMM", "ICAP", "ICAR",
    "ICARE", "ICAS", "ICAT", "ICAVE", "ICAYS", "ICC", "ICCSA", "ICCUS", "ICEA", "ICEL",
    "ICEP", "ICESM", "ICF", "ICG", "ICGDE", "ICGVN", "ICI", "ICIAR", "ICISA", "ICMV",
    "ICO", "ICONA", "ICQ", "ICREA", "ICSC", "ICTE", "ICTEA", "ICTED", "ICUAP", "ICYS",
    "IDABA", "IDAC", "IDAF", "IDAI", "IDAM", "IDAP", "IDASA", "IDC", "IDDEA", "IDDP",
    "IDE", "IDEE", "IDEFT", "IDELE", "IDER", "IDESA", "IDF", "IDGA", "IDHI", "IDICH.",
    "IDIN", "IDISA", "IDIT", "IDM", "IDMAR", "IDMJI", "IDN", "IDP", "IDQ", "IDR", "IDRG",
    "IDSAA", "IDT", "IEAEY", "IEASA", "IEBEM", "IECM", "IECO", "IEDEP", "IEDF", "IEDIS",
    "IEE", "IEEA", "IEEC", "IEEG", "IEEM", "IEEPO", "IEEQ", "IEEZ", "IEFCP", "IEHUM",
    "IEMA", "IEMB", "IEMS", "IEPAC", "IEPC", "IEPSA", "IER", "IES", "IESA", "IESAM",
    "IESCH", "IESDE", "IESE", "IESEG", "IESH", "IESO", "IESPA", "IEST", "IETA", "IEU",
    "IEXE", "IFAD", "IFAL", "IFE", "IFEP", "IFEQ", "IFF", "IFG", "IFL.", "IFR", "IFREM",
    "IFRO", "IFUAP", "IFX", "IG", "IG&G", "IGEOF", "IGES", "IGI", "IGIFE", "IGRA", "IGS",
    "IGT", "IHD", "IHDEA", "IHG", "IHO", "IHPG", "IHV", "IIB", "IIE", "IIF", "IIGEJ",
    "IIH", "IIHS", "IIJ", "IILL", "IIMAS", "IIMSS", "IIPAC", "IIPCS", "IISUE", "IITCA",
    "IITS", "IJ", "IJAS", "IJC", "IJCF", "IJSUD", "IKEA", "IKEAF", "IKEPA", "IKP", "IKPC",
    "IL", "ILAT", "ILB", "ILC", "ILM", "ILSB", "ILSO", "ILTED", "ILV", "ILVEM", "IMA",
    "IMACP", "IMAD", "IMAGA", "IMAGO", "IMAH", "IMAIP", "IMAJ", "IMAL", "IMASA", "IMAT",
    "IMBSA", "IMBV", "IMC", "IMCAH", "IMCED", "IMCME", "IMD", "IMDEC", "IMDEM", "IMDI.",
    "IMDW", "IMEC", "IMECA", "IMEDI", "IMEFI", "IMEI", "IMEJ", "IMEM", "IMEP", "IMEST",
    "IMEX", "IMFI", "IMFV", "IMIEM", "IMIPE", "IMISA", "IMJU", "IMM", "IMMA", "IMMAC",
    "IMMEX", "IMMP", "IMMSA", "IMN", "IMOP", "IMPA", "IMPAP", "IMPER", "IMPEX", "IMPI",
    "IMQH", "IMS", "IMT", "IMTA", "IMU", "IMUVI", "INACE", "INAES", "INAES.", "INAIP",
    "INAOE", "INAP", "INAVA", "INAX", "INCA", "INCAN", "INCAP", "INCAY", "INCO", "INCOM",
    "IND.", "INDAN", "INDAR", "INDDE", "INDEM", "INDEP", "INDRE", "INECU", "INEE", "INEEA",
    "INEEL", "INEP", "INER", "INESA", "INGRO", "INIX", "INMAM", "INMAQ", "INMED", "INNIO",
    "INNN", "INNSZ", "INOAC", "INPA", "INPI", "INR", "INSA", "INSME", "INSP", "INSUR",
    "INSUS", "INT.", "INTEC", "INTEN", "INU", "INVEA", "INVI", "INWK", "IO", "IOA", "IOVA",
    "IPAE", "IPB", "IPC", "IPCA", "IPCS", "IPE", "IPEFH", "IPEO", "IPETH", "IPIA", "IPISA",
    "IPJ", "IPLAC", "IPM", "IPMP", "IPO", "IPRL", "IPTE", "IPUM", "IPV", "IQA", "IQESA",
    "IQFA", "IQV", "IRAIS", "IRAME", "IRAVI", "IRBAO", "IREGA", "IRESA", "IRM", "IROX",
    "IRRSA", "IRVET", "IS", "ISAAK", "ISAME", "ISAO", "ISAPD", "ISAR", "ISASA", "ISAT",
    "ISB", "ISC", "ISCA", "ISCCA", "ISD", "ISEA", "ISEEG", "ISEF", "ISEGG", "ISEI", "ISEM",
    "ISEO", "ISES", "ISESA", "ISETI", "ISG", "ISIDM", "ISM", "ISMEV", "ISMEX", "ISO",
    "ISOLA", "ISP", "ISPK", "ISSE", "ISSEA", "ISSET", "ISTC", "ISU", "ISUR", "ISY", "ITAC",
    "ITACA", "ITACE", "ITAG", "ITAHT", "ITAMI", "ITAN", "ITAVU", "ITC", "ITCA", "ITCG",
    "ITCH", "ITCM", "ITCR", "ITCS", "ITD", "ITE", "ITEA", "ITEC", "ITECH", "ITES", "ITESI",
    "ITESO", "ITFI", "ITG", "ITIFE", "ITISA", "ITJ", "ITLA", "ITM", "ITMH", "ITOM", "ITP",
    "ITRA", "ITSAV", "ITSCH", "ITSH", "ITSI", "ITSX", "ITSZ", "ITUE", "ITW", "ITZ", "ITZI",
    "IUBA", "IUCOP", "IUDM", "IUEM", "IUFIM", "IUKW", "IUMM", "IUP", "IUPAC", "IUR",
    "IURD", "IUSA", "IUV", "IUVYC", "IUYET", "IVC", "IVEA", "IVEC", "IVEI", "IVEY", "IVI",
    "IVM", "IVR", "IVSSA", "IWORO", "IXM", "IXXE", "IZ", "IZC", "IZEA", "IZK", "IZP",
    "IZPOL", "IZT", "IZTAC", "J'CH", "J.B.", "J.F.", "J.J", "J.M.", "J.N", "J.P", "J.R",
    "J.R.", "J.S.", "JAAC", "JAADS", "JABA", "JABE", "JAC'S", "JADIS", "JADR", "JAES",
    "JAFER", "JAFRA", "JALEP", "JAMCA", "JANEL", "JAODY", "JAPAC", "JAPAM", "JAPEM",
    "JAPEQ", "JAPI", "JAPSA", "JARIS", "JARR", "JASA", "JASPI", "JAT", "JAVAL", "JAVO´S",
    "JAVW", "JAYOR", "JAZS", "JBT", "JBU", "JCB", "JCH", "JCK", "JCN", "JDN", "JDR",
    "JE&KA", "JEAH", "JEDEY", "JEIEM", "JEMAM", "JENO", "JENY", "JEVAM", "JEY", "JF",
    "JFC", "JFCA", "JFK", "JFM", "JFO", "JFR", "JGC", "JGN", "JGO", "JH", "JHE", "JHEA",
    "JHM", "JHO", "JHV", "JI", "JIB", "JIC", "JID", "JIKA", "JIMAR", "JIMM", "JIMSA",
    "JIPAM", "JIRIS", "JISA", "JJC", "JJR", "JKA", "JKESA", "JKK", "JKL", "JKM", "JLCA",
    "JLL", "JLM", "JLN", "JLP", "JLR", "JLSAA", "JMC", "JMLG", "JMM", "JMP", "JMR", "JMX",
    "JMZ", "JN", "JN.", "JNM", "JOBEN", "JOCA", "JOMA", "JOSAN", "JOV", "JPII", "JQ",
    "JR'S", "JR.", "JRC", "JRG", "JRM", "JRS", "JSH", "JSM", "JSP", "JSQ", "JTC", "JTEKT",
    "JUCA", "JUMAP", "JUVEN", "JVC", "JVP", "JVR", "JVS", "JW.ORG", "JY", "JYR", "JÀPPI",
    "K+A", "KAAS", "KABIN", "KAHAL", "KAIA", "KAIO", "KAKAO", "KALP", "KAMAX", "KAMM",
    "KANA", "KANDO", "KANI", "KANKU", "KARE", "KARMO", "KARRZ", "KARSA", "KAUIL", "KBB",
    "KBR", "KCC", "KCF", "KCM", "KCSM", "KD", "KDM", "KEEM", "KEF", "KEMM", "KER", "KETS",
    "KEUKA", "KEYRI", "KGK", "KH", "KHAM", "KHC", "KHS", "KI", "KIKIN", "KIMA", "KIMAK",
    "KIMAR", "KIMBE", "KINDY", "KINE", "KINEF", "KIO", "KIPP", "KIS", "KIU", "KLE",
    "KLEOS", "KLIM", "KLIMA", "KMR", "KOE", "KOMEX", "KONE", "KORA", "KOREY", "KORIA",
    "KORU", "KPACK", "KQ", "KRD", "KRUJI", "KS", "KSK", "KT", "KTBO", "KUA", "KUKA", "KUM",
    "KUMHO", "KUMI", "KUNEM", "KUPER", "KUUN", "KWB", "KWX", "KYB", "KYMA", "KYO",
    "K´IWIK", "KÜA", "L'BEL", "L+B", "L.A.T.A", "L.B.M", "L.E", "L.G.", "L.M.", "L.P",
    "L.P.", "L.R.F.G", "L.S.", "LAAR", "LABBS", "LABIX", "LABSA", "LABSI", "LACI", "LADE",
    "LADU", "LAGA", "LAJJY", "LANC", "LANCO", "LANIA", "LANK", "LAPEM", "LAPI", "LARE",
    "LAUAK", "LAVO", "LB", "LBBS", "LBX", "LCB", "LCC", "LCF", "LCH", "LCM", "LCT", "LD",
    "LDC", "LDCG", "LDG", "LDJ", "LDM", "LDP", "LE", "LEAA", "LEBA", "LEDEX", "LEDI",
    "LEDOM", "LEEND", "LEFIX", "LEIT", "LEOBA", "LEP", "LEVSA", "LEXAM", "LF", "LFC",
    "LFT", "LFVP", "LGM", "LGR", "LHB", "LHESH", "LHT", "LICA", "LICO", "LIDE", "LIDES",
    "LIDI", "LIDS", "LIEBE", "LIII", "LIMEP", "LIMP", "LIMSA", "LINC", "LIQ", "LJ", "LK",
    "LKL", "LKY", "LL", "LLDM", "LMA", "LMB", "LMD", "LMH", "LMS", "LN", "LOAR", "LOB",
    "LODES", "LOGAG", "LOGIX", "LOGU", "LOGYX", "LOKA", "LOLE", "LOMA.", "LONAS.", "LOOL",
    "LOON", "LOYFA", "LP.", "LPA", "LPC", "LPJ", "LPO", "LRC", "LRD", "LRH", "LSA", "LSG",
    "LSM", "LTA", "LTC", "LTDLE", "LTM", "LTP", "LTX", "LUAR", "LUBRI", "LUFT", "LUGA",
    "LUM", "LUMAC", "LUMAE", "LUME", "LUXUS", "LUZO", "LUZOM", "LV", "LWT", "LXXV", "LYCO",
    "LYM", "LZ", "LZC", "LZD", "LÂVIU", "M.C.", "M.D.", "M.F.", "M.R", "M.V.Z", "MA+KH",
    "MACAY", "MACG", "MACO", "MACSO", "MADAI", "MADI", "MADU", "MAE", "MAEN", "MAF",
    "MAFA", "MAFE", "MAHIN", "MAHZ", "MAIC", "MAK'S", "MAKA", "MAKS", "MALAK", "MALM",
    "MALUZ", "MANIX", "MANZO", "MAOC", "MAOSS", "MAPEI", "MAPI", "MAPO", "MAPY", "MAQ",
    "MAQIO", "MAQUE", "MAQUI", "MARAB", "MARBU", "MARDÓ", "MARED", "MARF", "MAROG",
    "MAROS", "MARSA", "MART.", "MARVI", "MARZA", "MASC", "MATIV", "MATVA", "MAV", "MAVER",
    "MAVET", "MAVI", "MAVIP", "MAXX", "MAXXI", "MAYE", "MAYPO", "MBE", "MBI", "MBK",
    "MBMI", "MBYDA", "MCAM", "MCAT", "MCB", "MCCR", "MCDS", "MCG", "MCH", "MCHK", "MCL",
    "MCM", "MCMT", "MCQ", "MCT", "MDC", "MDI", "MDK", "MDL", "MDM", "MDZ", "ME", "MECC",
    "MEED", "MEFO", "MEG", "MEGOM", "MEIK", "MEIPE", "MEISA", "MEIZA", "MELE", "MELRI",
    "MEMCO", "MEPSA", "METSI", "MEYLU", "MFC", "MFG", "MFI", "MG.", "MGA", "MGD", "MGP",
    "MGT", "MHC", "MHIYH", "MHMG", "MHQ", "MIAW", "MICH.", "MIDAM", "MIEPI", "MIMBE",
    "MIPC", "MIPSA", "MISAM", "MISC.", "MISHI", "MISTA", "MITIV", "MITL", "MITU", "MIYAC",
    "MIYM", "MKP", "MLH", "MLM", "MLS", "MLS.", "MLV", "MMAC", "MMAPO", "MMC", "MMIT",
    "MMK", "MMP", "MMPB", "MMPC", "MMS", "MMV", "MN", "MO+F", "MOCKA", "MODEC", "MODHO",
    "MOE'S", "MOLET", "MOLEX", "MOMO", "MONAT", "MONLY", "MOPAR", "MOPI", "MORFA", "MORVO",
    "MOUL", "MOVA", "MOVSA", "MPC", "MPD", "MPPC", "MPPD", "MPT", "MR.CAN", "MRCI", "MRE",
    "MRIC", "MRO", "MRT", "MSD", "MSP", "MSPS", "MSPV", "MSSL", "MST", "MSTC", "MSTI",
    "MTB", "MTI", "MTJ", "MTL", "MTPM", "MTQ", "MTR", "MTT", "MUAC", "MUAS", "MUFO",
    "MUGA", "MUMI", "MUNET", "MURA", "MUREH", "MUSSI", "MUV", "MUXA", "MVCAR", "MVL",
    "MVM", "MVR", "MVWPC", "MVZ.", "MW", "MWV", "MX.", "MXBR", "MXM", "MXTC", "MYC",
    "MYCAR", "MYEL", "MYG", "MYID", "MYL", "MYLSA", "MYMSLP", "MYO", "MYPCO", "MYPSA",
    "MYR", "MYS", "MYSH", "MZ", "MZO", "MZT", "MŌDENA", "N.A.", "N.A.O.S.A.", "N.C", "N.S",
    "N.V.", "NAES", "NAFRA", "NAIA", "NAJIL", "NAKÚ", "NALCO", "NANOK", "NANU", "NAOSA",
    "NARC", "NASG", "NASU", "NAX", "NAYAR", "NAZUR", "NB", "NBCC", "NCA", "NCC", "NCR",
    "NCS", "ND", "NDP", "NE", "NEA", "NEARE", "NECH", "NECS", "NEFER", "NELSY", "NELY",
    "NENI", "NEXEN", "NEXTI", "NEYNO", "NFFS", "NFNTO", "NFX", "NGE", "NGM", "NHG", "NIB",
    "NIGT", "NIMA", "NIMEX", "NINIO", "NIP", "NISAC", "NISI", "NITAS", "NIZBA", "NK",
    "NKC", "NKG", "NKP", "NKS", "NLU", "NM", "NNK", "NNR", "NOLIS", "NONIS", "NOVAE",
    "NPM", "NPN", "NR", "NRT", "NS", "NSK", "NSM", "NSO", "NTN", "NTRA.", "NTS", "NTT",
    "NTX", "NU", "NUA", "NUBA", "NUOH", "NUOVO", "NUSSA", "NUTME", "NUVA", "NV", "NWL",
    "NXP", "NYCE", "NYL", "NYLCO", "NYX", "NZAKI", "O.C", "OA+3R", "OAE", "OAPAS", "OAX.",
    "OAXIS", "OBCE", "OBGYN", "OBREK", "OCAVM", "OCD", "OCDC", "OCEJO", "OCM", "OCRA",
    "OCTLI", "OCV", "OCXO", "OD", "ODAE", "ODATA", "ODC", "ODIFA", "ODL", "ODUM", "ODY",
    "OEB", "OFCA", "OFD", "OFTV", "OFTV.", "OGGI", "OGGUN", "OHG", "OI", "OIC", "OILSA",
    "OIMSA", "OIP", "OISA", "OKAME", "OKM", "OKO", "OKTAN", "OL", "OLRAM", "OLX", "OLYMH",
    "OLÍN", "OMADI", "OMAJA", "OMAÑA", "OMD", "OME", "OMEP", "OMISA", "OMYA", "ONEST",
    "ONORA", "ONU", "OOAD", "OOC", "OOP", "OOTBX", "OPARI", "OPC", "OPD", "OPDM", "OPKO",
    "OPL", "OPLE", "OPM", "OPSA", "OPSIC", "OR", "ORBAR", "ORC", "ORFIS", "ORMA", "OROC",
    "ORP", "ORPI", "ORT", "ORTEC", "ORTUS", "ORV", "OSG", "OSHMA", "OSMAR", "OSMO", "OSTO",
    "OTC", "OTP", "OUI", "OUMP", "OX", "OXXI", "OYM", "OZ", "P&NINE", "P.A.B.I.C.",
    "P.A.S", "P.A.S.", "P.D.M.U.", "P.E.A", "P.E.T.O", "P.F", "P.F.", "P.I.", "P.I.V.",
    "P.S.", "P.T.A.R", "P.V.", "PA", "PAASA", "PAAT", "PACS", "PACSA", "PADI", "PAEV",
    "PAFFA", "PALIA", "PAMA", "PAMAR", "PANAM", "PANÍA", "PAOSA", "PAOT", "PAPAN", "PARK.",
    "PARVE", "PAS", "PASVI", "PAWN", "PAXSA", "PB", "PBC", "PBF", "PBI", "PBQ", "PCC",
    "PCCAT", "PCG", "PCI", "PCL", "PCP", "PCTV", "PCTY", "PCVCS", "PCVG", "PDH", "PDHCDMX",
    "PE", "PEASA", "PEBRA", "PEDRE", "PEFSA", "PEGG", "PEIS", "PEKO", "PELU", "PEMSA",
    "PEPIN", "PEPIS", "PERI", "PESA", "PEVIA", "PEX", "PF", "PFC", "PFN", "PFV", "PGE",
    "PGI", "PGIIE", "PGJCDMX", "PGJDF", "PGJEM", "PGJH", "PGP", "PH", "PHASA", "PHC",
    "PHM", "PIBSA", "PIEC", "PIKI", "PIKMI", "PILBA", "PILSA", "PIMA", "PIMSA", "PINSA",
    "PIPSA", "PIQ", "PIQ.", "PIREC", "PIRÉ", "PISU", "PITSA", "PIVA", "PIVO", "PIWI", "PJ",
    "PJCDMX", "PJE", "PJE.", "PJEP", "PJEV", "PJH", "PKDO", "PKF", "PKS", "PLADI", "PLAGO",
    "PLAMI", "PLASA", "PLIMA", "PLM", "PLP", "PLUUS", "PMD", "PMF", "PMG", "PMI", "PMKG",
    "PMP", "PMU", "PMX", "POMAC", "PONX", "POSCO", "PPC", "PPCES", "PPJE", "PPM", "PPNNA",
    "PPQ", "PQ", "PQC", "PQF", "PQM", "PQP", "PQS", "PQT", "PR", "PRAAT", "PRAME", "PRASA",
    "PREDO", "PREMO", "PREVO", "PREX", "PRGX", "PRIM.", "PRK", "PROF.", "PROVA", "PSA",
    "PSAI", "PSAV", "PSF", "PSI", "PSIC", "PSL", "PSM", "PSMA", "PTB", "PTH", "PTI",
    "PTROL", "PTT", "PUCHY", "PUQ", "PUQSA", "PUYI", "PVI", "PVL", "PVR", "PVRPV", "PWO",
    "PXI", "PYG", "PYLSA", "PYMSA", "PYR", "PZ.", "PZTM", "Q.R", "Q.ROO", "QAM", "QAYA",
    "QB", "QBE", "QBO", "QCS", "QDC", "QDI", "QFB", "QFM", "QK", "QL", "QM", "QP", "QR",
    "QRO.", "QS", "QSB", "QSM", "QSR", "QST", "QT", "QUCT", "QUMA", "R.'.L.'.S.'.", "R.A",
    "R.H", "R.P.", "R.P.P.", "RA", "RA&LE", "RABE", "RABEE", "RABI", "RACO", "RADI",
    "RADOX", "RAEG", "RAFI'S", "RAFUL", "RAGO", "RAGSA", "RAICO", "RAK", "RALCA", "RALI",
    "RALO", "RAMAG", "RAMAR", "RAME", "RAMOY", "RAMPE", "RAMSA", "RAMSE", "RAPS", "RASRR",
    "RAV", "RAVA", "RAVAR", "RA_0029", "RBI", "RCCES", "RCI", "RD", "RDCC", "RDCM", "RDM",
    "RDP", "RDQ", "RE", "REAM", "REBA", "REDCO", "REDI", "REDSA", "REFUA", "REGSA",
    "REIMO", "REK", "REKMA", "REM", "REM'S", "REMAF", "REMAX", "REMEX", "REMOE", "REPEC",
    "REPSS", "REXAM", "REYMA", "RFG", "RFM", "RGA", "RGL", "RGO", "RGR", "RGS", "RGZ",
    "RI", "RIAMA", "RIAP", "RIB", "RICAP", "RICMA", "RICOH", "RICSA", "RIDSA", "RIE",
    "RIESA", "RIJK", "RIK", "RILC", "RIMSE", "RIMZA", "RIOMA", "RIONA", "RISO", "RIVES",
    "RJ", "RJC", "RKL", "RKM", "RLAM", "RLD", "RLV", "RMC", "RMGA", "RMP", "RMX", "RNI",
    "RO", "ROA.", "ROCAR", "ROCEL", "ROCH", "RODI", "RODOG", "RODS", "ROFAM", "ROGA",
    "ROGE", "ROGSA", "ROHA", "ROJ", "ROJI", "ROKAS", "ROLYS", "ROMEN", "ROMI", "RONAL",
    "RPBI", "RPC", "RPS", "RPT", "RRC", "RRE", "RRHH", "RROL", "RRU", "RSB", "RSJ", "RSMX",
    "RSO", "RST", "RSU", "RTC", "RTR", "RTS", "RTV", "RUBA", "RUBAM", "RUCIO", "RUMA",
    "RUNSA", "RUZA", "RVC", "RVI", "RVW", "RVZ", "RW", "RY", "RYC", "RYE", "RYM", "RYMCO",
    "RYN", "RYSA", "RYSE", "RYSI", "RYU", "RZ", "S.A.B.E.S", "S.A.DE", "S.A.E.", "S.A.P.I",
    "S.B.", "S.C.L", "S.C.P.", "S.C.T.", "S.D.N.", "S.E", "S.E.", "S.E.C.E", "S.E.M",
    "S.G.C", "S.I.A.", "S.J.", "S.L.P", "S.L.P.", "S.M.", "S.N.T.S.A", "S.N.T.S.S",
    "S.O.S", "S.P.", "S.P.R.", "S.R", "S.R.E", "S.S", "S.S.A.", "S.S.P", "S.S.P.",
    "S.T.C.", "S.T.F.R.M.", "S.T.P.R.M", "S.T.R.M.", "S.U.T.G.D.", "S.V", "S.XXI", "SA.",
    "SABIC", "SACBE", "SACH", "SACM", "SADAT", "SAEN", "SAES", "SAESA", "SAFIT", "SAGI",
    "SAGO", "SAGS", "SAHOP", "SAILE", "SAIT", "SALAT", "SALL!", "SALME", "SALMI", "SALPA",
    "SALU", "SAMAR", "SAMCO", "SAMDO", "SAMEX", "SAMMA", "SAMO", "SANAC", "SANBA", "SANFE",
    "SANJE", "SANKO", "SANOH", "SANY", "SAOS", "SAPAC", "SAPAL", "SAPAP", "SAPAS", "SAPAZ",
    "SAPSA", "SAPX", "SARE", "SAREN", "SAROS", "SASE", "SATEG", "SATI", "SATIS", "SATS",
    "SAV", "SAVI", "SAVSA", "SAXUM", "SAYIL", "SAZA", "SBR", "SC.", "SCAP", "SCARM",
    "SCCP", "SCHUZ", "SCI", "SCIO", "SCL", "SCLA", "SCM", "SCOOL", "SCOP", "SCOSI", "SCS",
    "SCTA", "SD", "SDTEV", "SE.", "SEAO", "SEBEC", "SEBN", "SEBSA", "SEC.", "SECAM",
    "SECSA", "SECTE", "SECTE·", "SECUD", "SEDAC", "SEDEA", "SEDER", "SEDI", "SEDIF",
    "SEDIS", "SEDSA", "SEER", "SEGA", "SEGEN", "SEGEY", "SEGPI", "SEIC", "SEIEM", "SEILI",
    "SEISA", "SEJ", "SEK", "SELCA", "SELEM", "SEMAC", "SEMEX", "SEMIN", "SEMIT", "SENI",
    "SENSI", "SEO", "SEPAF", "SEPH", "SEPI", "SEP´S", "SERAJ", "SERDI", "SERMA", "SERME",
    "SERTA", "SERVY", "SESA", "SESEQ", "SETMA", "SETSE", "SEUM", "SEUNO", "SEV", "SEVE",
    "SEVIC", "SEW", "SEWS", "SEYSA", "SF", "SFA", "SFR", "SFT", "SGE", "SGM", "SGP", "SGS",
    "SGSEI", "SGT", "SHAK", "SHER", "SHITO", "SHIZI", "SI.O.S.", "SIA", "SIAA",
    "SIAP", "SIAPA", "SIASA", "SIAT", "SICAM", "SICOM", "SICPA", "SICRH", "SICSA", "SIDA",
    "SIDET", "SIDOE", "SIEQ", "SIF", "SIFRA", "SIGE", "SIGI", "SIGSA", "SIICR", "SIIES",
    "SIIQ", "SIISA", "SIIT", "SIIX", "SILCA", "SILE", "SILEO", "SIMAC", "SIMCA", "SIME",
    "SIMEL", "SIMP", "SIOP", "SIOSA", "SIPCI", "SIPEC", "SIPGO", "SIPI", "SIPRO", "SIPSE",
    "SIREM", "SIRSA", "SITEV", "SITYM", "SIVOC", "SIXA", "SJC", "SJD", "SJF", "SJI", "SJR",
    "SK", "SKA", "SKID", "SKIMS", "SKTEC", "SLB", "SLE", "SLI", "SLMF", "SLVDR", "SLVJ",
    "SM.", "SMA", "SMAC", "SMAE", "SMAOT", "SMAPA", "SMAR", "SMB", "SMCH", "SMD", "SMDIF",
    "SME", "SMG", "SMH", "SMIA", "SMIS", "SMM", "SMO", "SMPC", "SMPS", "SMR", "SMS",
    "SMSEM", "SMT", "SMTP", "SMU", "SMX", "SN", "SNB", "SNC", "SNDIF", "SNE", "SNICS",
    "SNM", "SNT", "SNTCB", "SNTCMM", "SNUP", "SOAE", "SOC", "SOCUM", "SOFMA", "SOGEM",
    "SOLAR.", "SOLED", "SOLVA", "SOMAR", "SOME", "SONUS", "SOP", "SORID", "SOSAN", "SOSY",
    "SOTHO", "SOTOP", "SOZO", "SP", "SPAT", "SPEC", "SPECC", "SPFA", "SPL*", "SPSC",
    "SPUM", "SPVM", "SRA.", "SRB", "SRD", "SRG", "SRJ", "SRX", "SSAM", "SSARC", "SSCCDMX",
    "SSEI", "SSEP", "SSI", "SSIA", "SSJ", "SSM", "SSO", "SSPA", "SSPCDMX", "SSPDF",
    "SSPSVB", "SSY", "SSZ", "ST", "ST.", "STA.", "STAG", "STARA", "STASE", "STAUO", "STB",
    "STC", "STIC", "STIM", "STIME", "STIQ", "STIRT", "STJ", "STM", "STOR", "STP", "STPRM",
    "STRM", "STUAZ", "STWI", "SUAPI", "SUBIN", "SUC.", "SUCO", "SUKHA", "SUKSA",
    "SUPER.", "SUSHI.", "SUTUC", "SUVI", "SV", "SVA", "SVAC", "SVC", "SVP", "SVVG", "SW",
    "SWC", "SWE", "SXVI", "SYCA", "SYCSA", "SYDEL", "SYH", "SYLKA", "SYLO", "SYMER", "SYO",
    "SYRED", "SYRMA", "SYSA", "SÍ", "SÚ", "T+H", "T.A.D.", "T.A.O", "T.A.R.", "T.G.I",
    "T.J.", "T.M", "T.M.", "T.R.A.M.D", "T.T", "T.V", "TAAAK", "TAAC", "TAASA", "TABER",
    "TACC", "TACO’N", "TAD.", "TADE", "TADEC", "TAGSA", "TAIR", "TALER", "TAMAC", "TAMM",
    "TAMSA", "TAMUL", "TANU", "TAORI", "TAOSA", "TAPO", "TAPSA", "TAPVS", "TAQ", "TARAL",
    "TATOS", "TATSA", "TATUS", "TAVY'S", "TAXAN", "TAXCA", "TAYGA", "TB", "TB&A", "TBA",
    "TBG", "TBI", "TBL", "TBM", "TBP", "TBWA", "TBZ", "TCC", "TCG", "TCI", "TCM", "TCN",
    "TCO", "TCVY", "TDGL", "TDL", "TDN", "TDS", "TDW", "TEB", "TEBSA", "TEEM", "TEG",
    "TEGAL", "TEKA", "TELSA", "TELY", "TEMAR", "TEMIX", "TEMU", "TENT", "TEPO", "TER",
    "TER.", "TESCI", "TESCO", "TESH", "TESVB", "TETI", "TETSA", "TEVA", "TEVEL", "TFC",
    "TFD", "TFJA", "TFJFA", "TFR", "TGB", "TGO", "TGQC", "TGS", "TGZ", "THB", "THD",
    "THDB", "THERM", "THK", "THL", "THR", "TIBA", "TIBAL", "TIBSA", "TICSA", "TIEV", "TIF",
    "TII", "TIII", "TIKMA", "TILH", "TIMLE", "TIMX", "TIREX", "TIRMA", "TITSA", "TIUSA",
    "TKC", "TKCH", "TKI", "TLAX", "TLH", "TLMOS", "TLN", "TLP", "TLQ", "TLV", "TMAQ",
    "TMC", "TMD", "TMF", "TMMGT", "TMT", "TMV", "TMX", "TNC", "TNG", "TNM", "TNS", "TO",
    "TOBON", "TOBSA", "TOEMI", "TOHUI", "TOJA", "TOLOC", "TOPSA", "TOPY", "TORKE", "TORNI",
    "TORZA", "TOTH", "TOTOL", "TOTO’S", "TOV", "TP", "TPCH", "TPCO", "TPHFG", "TPK",
    "TPMS", "TPQ", "TPT", "TQO", "TR", "TRACC", "TRADA", "TRAK", "TRAT", "TRAUB", "TRB",
    "TREME", "TRENA", "TRG", "TRIPY", "TROB", "TRS", "TRT", "TRV", "TRX", "TRYP", "TS",
    "TSCO", "TSG", "TSJ", "TSJCDMX", "TSL", "TSO", "TST", "TSYS", "TT", "TTC", "TTCM",
    "TTF", "TTT", "TUCZA", "TULI", "TUMSA", "TUR", "TURZ", "TUSH", "TUSUG", "TUXX",
    "TUYAI", "TUZA", "TVDR", "TVMAS", "TVP", "TW", "TWB", "TWIGA", "TX", "TYKCCTV",
    "TYRSA", "TYRSO", "TYT", "TZ", "TZL", "TÚ", "TÛR", "T•S•R", "U.A.D.Y.", "U.A.E.M.",
    "U.A.M", "U.A.N.", "U.A.S.", "U.B.R.", "U.H", "U.H.M", "U.H.M.", "U.M.F", "U.M.F.",
    "U.M.F.H", "U.M.R", "U.M.R.", "U.P.C.", "U.P.M.", "U.P.N", "U.R.S.E.", "U.S.",
    "U.S.A.E", "U.S.E.", "UA", "UAA", "UAAM", "UACAM", "UACM", "UACOM", "UADY", "UAEH",
    "UAEH:", "UAEM", "UAG", "UAL", "UAMI", "UAMP", "UAN", "UAP", "UAPE", "UAPH", "UAPI",
    "UAPT", "UASLP", "UAZ", "UB", "UBBJ", "UBBJG", "UBC", "UBJ", "UBM", "UBR", "UC", "UCA",
    "UCAD", "UCAP", "UCC", "UCCA", "UCCE", "UCD", "UCDR", "UCE", "UCEM", "UCIC", "UCLAH",
    "UCMA", "UCOL", "UCTA", "UDA", "UDAIM", "UDAL", "UDD", "UDEEI", "UDEFA", "UDEI",
    "UDEME", "UDES", "UDHEM", "UDIF", "UDITI", "UDLA", "UDLAP", "UDN", "UDON", "UEAON",
    "UEAP", "UECS", "UEEM", "UELT", "UEPI", "UESO", "UF", "UFR", "UFRAM", "UG", "UGM",
    "UGMEX", "UGROY", "UGRSV", "UGTO", "UH", "UH.", "UHV", "UI", "UIC", "UIES", "UIPPE",
    "UIW", "UJAT", "ULAG", "ULEM", "ULLI", "ULMA", "ULSA", "ULSAP", "UM", "UMAD", "UMAEL",
    "UMAG", "UMAI", "UMARE", "UMB", "UMC", "UMCE", "UMD", "UME", "UMECA", "UMED", "UMENE",
    "UMER", "UMES", "UMEVE", "UMF.", "UMFH", "UMG", "UMH", "UMNSH", "UMSA", "UMSNH",
    "UMSS", "UNAC", "UNAM.", "UNERI", "UNETE", "UNEVT", "UNF", "UNFPA", "UNG", "UNHER",
    "UNHO", "UNIAC", "UNIC", "UNIEM", "UNILA", "UNIQ", "UNIR", "UNISA", "UNITE", "UNIVA",
    "UNNE", "UNP", "UNPA", "UNSA", "UO", "UOU", "UPAEP", "UPAM", "UPAV", "UPB", "UPCI",
    "UPD", "UPDM", "UPE", "UPEM", "UPHM", "UPI", "UPIBI", "UPIIH", "UPIIT", "UPS.",
    "UPSRJ", "UPSUM", "UPT", "UPZMG", "UQI", "UQROO", "UR", "URANY", "URB.", "UREM", "URI",
    "URIA", "URIAN", "URID", "URIS", "URSE", "URSS", "URSUA", "URVAN", "URVEM", "USAE",
    "USAEP", "USANA", "USBI", "USEP", "USET", "USMC", "USSAC", "USU", "USUMA", "UTA",
    "UTAN", "UTCAM", "UTCV", "UTD", "UTECA", "UTECI", "UTEG", "UTEL", "UTEP", "UTEZ",
    "UTIM", "UTJ", "UTM", "UTMIR", "UTNA", "UTP", "UTS", "UTSEM", "UTSJR", "UTSMA",
    "UTSOE", "UTSV", "UTTEC", "UTV", "UTVAM", "UTVT", "UTX", "UTZMG", "UUDJ", "UUIS",
    "UVAE", "UVAQ", "UVB", "UVC", "UVEG", "UVEQ", "UVHM", "UVIM", "UVISA", "UVP", "UVR",
    "UVT", "UX", "V.I.P.", "V.R", "VA&ZA", "VADA", "VAG", "VALA'Z", "VALBA", "VALVA",
    "VALVO", "VAMSA", "VANEK", "VAPSA", "VAPY", "VARS", "VASA", "VASC", "VAZNI", "VBH",
    "VBT", "VBW", "VCA", "VCT", "VD", "VDE", "VDF", "VDM", "VD_0197", "VECAR", "VECSA",
    "VEIE", "VEMAX", "VERLU", "VETAJ", "VETKA", "VETRO", "VETT", "VFA", "VFG", "VFX",
    "VGI", "VHC", "VIBA", "VIBHO", "VICAM", "VICMA", "VICSA", "VIESA", "VIGEN", "VIKA",
    "VIKAM", "VIKAT", "VIMAH", "VIMAR", "VIMAS", "VIOS", "VIRKO", "VIRLV", "VIRSA",
    "VISUM", "VITAR", "VIU", "VIVET", "VIXA", "VIYAN", "VJ", "VJD", "VJS", "VLIZ", "VLN",
    "VLR", "VM", "VMC", "VML", "VMN", "VMW", "VNV", "VO", "VOF", "VOGA", "VOGAR", "VOLCA",
    "VOTIA", "VPA", "VPM", "VPS", "VQ", "VRAF", "VRAI", "VRE", "VRM", "VRS", "VRTKL",
    "VSA", "VSB", "VSCOM", "VSR", "VT", "VTS", "VVC", "VVQ", "W&GPM", "W.A.", "W.C",
    "W.C.", "WAHS", "WDC", "WE", "WEC", "WEELY", "WESCO", "WESOS", "WFI", "WH", "WHM",
    "WHS", "WIDEX", "WIIN", "WK", "WKC", "WKK", "WM", "WN", "WOCO", "WOL", "WOM", "WP",
    "WPBR", "WR", "WRC", "WSS", "WT", "WV", "WW", "WWBTL", "WWF", "WWS", "X.Y", "XA",
    "XAIL", "XC", "XCC", "XEVT", "XEW", "XHCCU", "XHCZMT", "XHPBCN", "XHSOM", "XHUTX",
    "XII", "XIKA", "XILEX", "XINS", "XL", "XLIX", "XN", "XOC", "XOCHI", "XOL", "XOOK",
    "XOTL", "XOTLA", "XP", "XPA", "XPE", "XPEN", "XR", "XS", "XT", "XTC", "XTRA", "XVII",
    "XW", "XXIV", "XXVII", "XYZ", "YAAB", "YACA", "YAFA", "YASA", "YAVIC", "YB",
    "YCR", "YDY", "YEK", "YG", "YIKON", "YJ", "YK", "YO", "YOAL", "YOKAI", "YOOC", "YOSY",
    "YOVOY", "YPASA", "YRS", "YSA", "YSY", "YUKII", "YU’VA", "YWCA", "Z.A", "Z.A.", "Z.I.",
    "Z.M.", "ZACIL", "ZADRO", "ZAED", "ZAFI", "ZAL", "ZANAH", "ZCL", "ZDA", "ZE", "ZEECO",
    "ZEFE", "ZEGO", "ZEMOG", "ZENTH", "ZEQUI", "ZER", "ZERE", "ZG", "ZH", "ZHAIA", "ZICA",
    "ZIH", "ZIX", "ZK", "ZKW", "ZLO", "ZM", "ZMG", "ZMM", "ZMP", "ZO", "ZOCOZ", "ZOI",
    "ZOMS", "ZOT", "ZP", "ZPC", "ZPN", "ZR", "ZRRG", "ZT", "ZTM.", "ZTV", "ZUDA", "ZUIZ",
    "ZUMAR", "ZUPPA", "ZV", "ZWAAN", "ZYAN", "ZÄNÄ", "´´SUCK´´", "ÁLBAR", "ÖME",
}

# Categorías que en el mapa deben ir como área y no como punto: la gasolinera,
# el estacionamiento y el aeropuerto ocupan un polígono, y de punto quedan mal
# dibujados y mal enrutados.
DEBEN_SER_AREA = {"GAS_STATION", "PARKING_LOT", "AIRPORT"}


# Las terminales de un aeropuerto sí van como punto: el área es el aeropuerto
# entero. Santiago lo pidió el 9-dic-2026 al ver "AICM Terminal 1" en la lista.
_RE_TERMINAL = re.compile(r"\bterminal(es)?\b", re.IGNORECASE)


def es_punto_que_debe_ser_area(cats, area, nombre=""):
    """¿Es de las categorías que piden área y está puesto como punto?"""
    if not cats or area:
        return False
    terminal = bool(_RE_TERMINAL.search(nombre or ""))
    return any(c in DEBEN_SER_AREA and not (c == "AIRPORT" and terminal)
               for c in cats)


# Categorías donde una calle no aplica: son accidentes geográficos y obras, no
# domicilios. No entran en la regla de "sin dirección" (sí en la ortografía).
# Santiago pidió sacarlas al ver la primera lista: salían ríos y lagunas.
# Los parques (PARK) también quedaron fuera, a petición suya el 9-dic-2026.
SIN_CALLE_EXENTAS = {
    "RIVER_STREAM", "SEA_LAKE_POOL", "CANAL", "DAM", "ISLAND", "FOREST_GROVE",
    "SWAMP_MARSH", "HILL_MOUNTAIN", "BEACH", "TUNNEL", "BRIDGE",
    "JUNCTION_INTERCHANGE", "RAILROAD_CROSSING", "SCENIC_LOOKOUT_VIEWPOINT",
    "PARK",
}

LOWERS = {"a", "de", "del", "y", "o", "en", "con", "por", "para", "al", "un", "una", "e", "u",
          "and", "at"}
CONDITIONAL_ARTICLES = {"el", "la", "los", "las"}
PREPOSITIONS = {"de", "del", "a", "en", "por", "con", "para", "al"}
# Marcas que se dejan tal cual, y solo en estas formas exactas (distingue mayúsculas)
KEEP_AS_IS = [
    # siglas revisadas 2026-11-19
    "MAPS", "DOT", "EXE", "AYO", "DEV", "BON", "KU", "USAR", "HULA", "GN.", "MicroComputación",
    "Bloom&Co", "*Delta*", "BubaBomb", "G.Santini", "VeryBereNails", "Sugar&Co", "Natura&Co",
    "AutoSeguro", "D´Angel", "SolarTech", "FisioStudio", "Z'Cruz", "IonDrive", "Ro&Co",
    "BarBento", "AsiaMex", "UrbanLab", "CupCakes", "LoSa", "TecnhoFusion", "FoodPark",
    "NexTrailers", "PhotoGraf", "ModaMedic", "CodeLand", "Lynk&Co", "TecnoByte", "CFLite",
    "CFMoto", "GymOn",
    "OXXO", "Oxxo", "Toks", "Tok's", "FirstCash",
    # marcas con mayúscula interna que marcó Santiago en el panel
    "CIBanco", "Back2Back", "SushiStar", "ABControl", "AlSuper", "BanBajio", "BanBajío",
    "BarberShop", "BocaPalma", "CADHaus", "CECyTeC", "CircleK", "CombuGas", "ConstruAlianza",
    "CrossSport", "DeMueble", "EnelX", "EvoFit", "FlexTec", "FullOK", "GamePlanet", "GmbH",
    "HairStyle", "IIbérica", "InnovaSport", "KickOff", "KinderClinik", "KiwiGo", "L’Anfora",
    "LagAcero", "LagunAcero", "LaserMex", "MacStore", "MiGasolina", "MiPlaza", "MyTAAC",
    "NoManches", "PetroLaguna", "PowerFit", "PressoTechnik", "ProFit", "ProHumanidad",
    "RamosPlanta", "SantaRita", "ServicePoint", "SkinMedical", "SonyGas", "Sta.Ma.",
    "Tee*Zone",
    # tercera tanda
    "BanRegio", "TodoGas", "EcoVía", "CargoGas",
    # cuarta tanda ("FullOk" y "FullOK" andan las dos en el mapa)
    "ChargeNow", "SuKarne", "DeAcero", "FullOk",
    # sexta tanda: marcas con mayúscula interna, se conservan tal cual
    "#TomaVinoMexicano", "*Terapia", "+Empanadas", "1Mundo", "2Dent", "3Pack", "5Punto7",
    "5aSec", "5áSec", "ABCNoticias.mx", "ADental", "AMM's", "ARclad", "AZcom", "AbaSeguros",
    "AccesoMunich", "AcuityBrands", "AeroCarga", "AeroMotor", "AeroMéxico", "AeroViajes",
    "AgroCapital", "AirWelding", "AkzoNobel", "AlPe", "AllergyCo", "AlterStudio", "AluGlass",
    "AmCham", "AmIgo", "AniDent", "ApTec", "AquaMatic", "AquaPro", "ArtLab", "ArteXpress",
    "ArtlieverSoul", "AtelierNails", "AurrerÁ", "AutoColores", "AutoExpress", "AutoGas",
    "AutoKam", "AutoLavado", "AutoScan", "AutoShampoo", "AutoVEN", "AyR", "BHermanos",
    "BLEventos", "BPwork", "BTan", "BabytoKid", "BackOffice", "BalloonBlack", "BanCoppel",
    "BanrRegio", "BarberClub", "BeSa", "BeerBus", "BiblioCiber", "BienEstar", "BinBit",
    "BodyShop", "BoleARTE", "BomBón", "BordArt", "BurGus", "CAtarina", "CBETis", "CBPesa",
    "CCLife", "CDerma", "CECyTE", "CENDINo.", "CHyO", "CIsa", "CarPack", "CarWash",
    "CardioLink", "CargoQuin", "CarneMart", "CasaBella", "CeCyTe", "CeDeReg", "CePeDi",
    "CediGrafic", "CerJuárez", "ChambaMart", "ChargePoint", "CheckPoint", "CiRgos",
    "CiberSpace", "CloudSourceIT", "CoMO", "ComNor", "ComRegio", "CombiTacos", "CompuMark",
    "CompuMax", "ConMet", "ConSiente", "ConfiabilidadMX", "ConvertiAuto", "CookiesCo",
    "CopyArq", "CorPo", "CoreMTY", "CorpoNext", "CorteAcero", "CotitaCake", "CoyotePark",
    "CrediMotors", "CrediSoluciones", "CrossFit", "CrossFitters", "CsoftMTY", "Cto.Duna",
    "CubboX", "CyR", "DGas", "DItalia", "DLimpieza", "DeArce", "DePesca", "DeWalt",
    "DeliCarnes", "DelySnack", "DentALRO", "DentaLumex", "DentalBO", "DentalMed",
    "DermaExperts", "DessAir", "DiGiLand", "DongJin", "Dr.Andrés", "Dra.Emma",
    "Dra.Esmarlyn", "Dra.Ingrid", "Dra.Leticia", "Dress’It", "DrinksLab", "D´Luxe",
    "D’Bazar", "D’Luxe", "EGOMode", "EZRide", "EasyPrint", "EcoBikes", "EcoClean",
    "EcoSistemas", "EconoDent", "EduKite", "ElFyr", "ElUro", "ElectroFerretería",
    "EnbalanC", "EnerSys", "EnvíoShop", "EpicGroup", "EscCha", "EstarBien", "EuroCar",
    "EverNeed", "EzMi", "FasTracKids", "FastKart", "FerTrade", "FerreTodo", "FibraMTY",
    "First.Cash", "FisioCelen", "FitClub", "FitFit", "FixerTech", "FlashPark", "ForLabs",
    "FotoLab", "FreshFood", "FrunchPop", "FullGas", "GTime", "GasOne", "GelMx",
    "GeoAventura", "GeoParque", "GerJor", "GilTrevino", "GoCredit", "GoldenSNT", "GrafTech",
    "GuerraGómez", "HGermano", "HNk", "HanMex", "HariMasa", "HemoVita", "HighPark",
    "HillSafe", "HiperLumen", "HomeCenter", "HomeDepot", "HomeTime", "HotDogs", "IBeauty",
    "IIRSAcero", "IPark", "IRspa", "IdeArte", "IglesiaSan", "ImplArt", "ImpresionArte",
    "InHedge", "InmediK", "InnoDent", "InnovMed", "InnovaMed", "InovaDent",
    "IntegraRedGreen", "IntegraTours", "IntelAir", "InteriMöbel", "InvoiceOne.mx", "IonBond",
    "IphoneLand", "JArdín", "JDIbarra", "JJr", "Jac&Ray", "JaecooLinda", "JazzConnexion",
    "JezLa", "KCrentas", "KalaMedia", "KeFotos", "KemKare", "KidsTown", "KindMed", "KirKot",
    "KooKay", "KwonDo", "LEDs", "LavaFresh", "LePizzeria", "Lic.Diego", "LivIn", "LoJack",
    "LogisAll", "LoviDent", "LozMer", "LyzChapa", "MEGAlogistics", "MItras", "MLTi",
    "MUultieléctrica", "MacGeek", "MacZone", "MadCoffee", "MagicWash", "MarCar", "MarMar",
    "MariLens", "Mario.Garza", "MarisQ8", "MarySal", "MaxiHome", "MaxiRent", "McCall",
    "McCarthy's", "McCarthys", "McCormick", "McFlys", "McGregor", "McKernan", "McKinley",
    "MecaniCar", "MedCare", "MedHome", "MediAcces", "MerKdon", "MercaDia", "MetroMeter",
    "MiniBodegas", "MonYor", "MoraZul", "MotoRad", "Mr.Bravo420", "Mr.Pizza", "NLMon",
    "NaturalFilms", "NeoMed", "NetPoint", "NewLighting", "NitroRx", "NorthSide",
    "NovedadesLa", "NovoDent", "NreLighting", "O.Spa.Salón", "OdontoMTY", "OmniSorce",
    "OnDerm", "OnlyFit", "OpenAg", "OrthoTrauma", "PGCina", "PIzza", "PRGarque",
    "PROducciones", "PaMiCampo", "Pak2Go", "PaqMex", "ParaMascotas", "PecasGarage",
    "PennyNailsStudio", "PenyRiel", "PepsicoI", "PerfecPack", "PermaChef", "PetLobby",
    "PetVet", "PetroCalibrations", "PetroMex", "PizzAndLove", "PlacitaG", "PlanNet",
    "PlastiSanta", "PlayCity", "PleniTÚ", "PodoClean", "PolyOne", "Pre*Star", "PreStar",
    "PrintWorks", "ProApoyo", "ProCell", "ProDynamics", "ProLogis", "ProMakeup", "ProMedic",
    "ProMesa", "ProMotros", "ProSESA", "ProSankin", "ProximityParks", "PyME", "QuieroChamba",
    "RTours", "RaJet", "Radiotec3D", "RayBar", "RayTools", "ReMax", "ReciLaurs",
    "RedExpress", "ReduClinic", "RefaccionariaDávila", "RegioCar", "RegioDental", "RegioLab",
    "RegioPack", "RelTek", "ReparacionesMTZ", "RigNet", "RuffusVet", "RyL", "S.A.de",
    "SAldivar", "SCyF", "SWISSLab", "SantaRosa", "SeAH", "SerMaCon",
    "ServiAcero", "SiberDay", "SisMex", "SkyGamers", "SmartFix", "SmileLab", "SolMex",
    "SonoViche", "SportAuto", "StarCluster", "StonCor", "SunSet", "SuperColchones",
    "SurtiPet", "SurtiSnack", "SyPPASA", "SysOp", "TLTerminals", "TOPAZdeluxe", "TRiBÜ",
    "TSCMex", "TUrgentes", "TaeHwa", "TaeKwonDo", "TakiMex", "TeFort", "TecBlue",
    "TecnoBlinds", "TecnoGam", "TecnoTinta", "TeknoBike", "TelePerformance", "TempZone",
    "TermoGas", "TicTac", "TiendaSoccer", "TintoLav", "TintoPet", "TodoDren", "TomaReto",
    "TomaVinoMexicano", "TopoChico", "TorRey", "TorreCID", "TortiTrigo", "TostiRegia",
    "TownHouse", "TransVidrio", "TranspadeX", "TresMásDos", "TurboLlantas", "TyT",
    "TydenBrooks", "UltraVioleta", "UnidadSanta", "UrbiVilla", "VIPs", "VaGO", "VaRo",
    "VeganMunch", "VetConnect", "VetDoctor", "ViBa", "ViBe", "VillaGon", "VivaAerobus",
    "WAsh", "WatSon", "WeClean", "WeWork", "WishLand", "WorldWide", "XBlaster", "XtraCurvy",
    "YGas", "YaRepara.com", "YanFeng", "YoTeCielo", "[E]Bosco", "[E]Matamoros", "eFC",
    "eFarma", "eValor", "enTecnología", "euroDólar", "iClean", "iD", "iLed", "iQ", "iR",
    "iRepair", "iShop", "iStay", "iStudy", "iWash", "moreEnglish", "nutriADN",
    "pARQUE", "vVsta",
    # quinta tanda
    "TecMilenio", "@Destination", "5àSec", "DePrizza", "MercaDía", "SwissLab", "AlEn",
    # séptima tanda
    "CECyTEC",
    # octava tanda
    "3Dental", "AlFaEs", "CBTis", "CECyTES", "MoldeArte", "SuperChivas", "TotalGas",
    "ViveBús",
    # novena tanda: marcas y nombres con forma propia
    "#My", "''Ing.", "+Bara", "24Hrs.", "3Boys", "3Dent", "5Elementos", "7Eleven",
    "Abts.CORONA", "Abts.EL", "Abts.GLORIA", "Abts.GUERRERO", "Abts.MARGARITA",
    "Abts.RINCONADA", "Abts.SUPER", "Abts.VIRGEN", "AgroDelta", "AgroEquipos",
    "AgroFertilizantes", "AppleBees", "ArqCOM", "ArquiStudio", "AscoTech", "AtlasProfilax",
    "AutoMax", "AutoMecánica", "AutoPartes", "AutoStar", "AutoTrans", "AutoTransporte",
    "BAires", "BajaMed", "BamBam", "BanBanjio", "BaseBall", "BellaVista", "BendiksenLaw*",
    "BetcrisHillo", "BipGas", "BlackWood", "BooBar", "BoriPan", "BurgerKing", "C.B.T.i.s",
    "CANO's", "CBTa", "CBeTIS", "CBtis", "CECyTEs", "CECyTe", "CEDis", "CETIs", "CETis",
    "CIGoM", "CIbanco", "CNyN", "CadToner", "CaliBaja", "CampoJjaime", "CandyBar",
    "CapillaSanta", "Carn.EL", "CarniceríaJessica", "CasaSpa", "CastNutrition", "CeMIE",
    "CecyTec", "CineMall", "CircuitHOME", "CoDental", "CoWorking120",
    "ColMex", "ComeCamila", "CommScope", "CompartamosBanco", "CompuCentro", "CompuDisc",
    "CompuFix", "ConCredito", "ConMed", "CopaCabana", "CopiK", "CowBoy", "CrehTE", "DHGas",
    "DPriza", "DeConcini", "DeVolada", "DentAll", "DentaLA", "DentalLife", "DermaClub",
    "DiesGas", "DigiControl", "DisFrutaMás", "Dist.HANZEL", "DiverSNTE", "DogLover",
    "DogoTOTE", "Dr.Wong", "D´Martlub", "D’Alicia", "D’Arteaga", "D’Gala", "D’Javier",
    "D’Lachi", "D’Monica", "ELight", "ESi08401", "ETech", "EcoGas", "EcoParque",
    "EcomiLed", "EconoTaxi", "EliteAudio", "EmbryoGen", "EquiBaja", "ExpoGan", "ExpreZion",
    "FOXPloration", "FarmaCon", "FerroAgro", "FerroMex", "FinYa", "FixUp",
    "Frut.FRANCISCO", "FyPSA", "GGTrailers", "GasAuto", "GasCo", "GasPasa", "GasroNora",
    "GastroMed", "GeO", "GecVac", "GeneBac", "GoFast", "GobBC", "GonGas", "GongGas",
    "GraficAR", "GrupoISA", "GuauGuau", "HidroGas", "HighSq.", "HighTtech", "HomeStore",
    "HotDogería", "IHop", "INFONAVIt", "IOn", "ImpreFast", "InstaDent", "InterAmericana",
    "InterCeramic", "InterJeans", "InterPlaza", "JJ's", "JRendon", "JingWah", "KarzoGas",
    "KeBURROS", "KeBurros", "KinesioMed", "KofC", "KoolKidz", "KyA", "LCh", "LaBoutique",
    "LaSalle", "LavaLola", "LavaPro", "LeyvaGas", "LibroMex", "LingoStars", "MArket",
    "MGFisiobienestar", "MRSolutions", "MaVi", "MacroPlaza", "MadO", "MadaMarket",
    "MagoLand", "MamaMia", "MariaBonita", "MasterFuel", "MatCO", "MaxiClean", "McCain",
    "McDental", "Mdo.DON", "Mdo.LA", "Mdo.NAJERA", "MecraMotors", "MedVet",
    "MediCan", "MediExcel", "MediMéxico", "MegaPan", "MegaPlast", "MercaChina", "MexLog",
    "MigueI", "MiniMarket", "MiraYork", "MotorZone", "MoveR", "MuscleFit", "MyVet",
    "MyaSalon", "NEOTech", "Na’Vicenta", "NeuroEstable", "NewCity", "NiñosMelchor",
    "NovaMed", "NovoFut", "OK2Charge", "OKCar4rent", "OReilly", "OfiMuebles", "OficeMart",
    "OldTJ", "OneSource", "OpenAG", "OptiVISTA", "OrAn", "OrthoRehab", "OyS", "PaintBall",
    "PanLuna", "PanaderÍa", "PeluKids", "PensionISSSTE", "PepsiCo", "PeriSur", "Pet'sMed",
    "PickBar", "PickUp", "PinkaBlooh", "PitBox", "PizzaBoy", "PizzaSon", "PremiumDent.",
    "PrendaMex", "PrimusLabs", "PrintCo", "ProAgro", "ProSolutions", "ProVet", "PromoMex",
    "Pt.MaxMart", "QualityPost", "QueRollo", "QuintoTulio", "R.De", "R.L.de", "RapiWash",
    "ReTa", "RealFood", "RedCo", "RedPetroil", "RefaGas", "RefreSnack", "RegalRexnord",
    "RendiChicas", "ReparaCar", "ReyLin", "RicheR", "RoCoos", "RockTenn", "RollerPark",
    "RollerRock", "SAM's", "SNTEnario", "SantoNiño", "ScarletRegina", "ServiGAS", "ShugÜ",
    "Sketch3Dmx", "SkyWorks", "SmartFit", "SmileBar", "SportBar", "StarGas", "StarTickets",
    "SuBodega!", "SumiNorte", "SunDeli", "SunMart", "SunRoll", "SuperISSSTE", "SuperLey",
    "SuperMarket", "SuperOxxo", "SurtAC", "SweetPlace", "TCm", "TITO's", "TJFitness",
    "TTelectronics", "TabColor", "TacoH", "TecNM", "TecnoParque", "TeleBachillerato",
    "TenChickenWaffles", "TerraSal", "TikTok", "TiresShop", "TopCar", "TopSkin",
    "TotalGAS", "TotalMedia", "TransGo", "TransPak", "TransUrge", "TresGuerras",
    "TruckMovers", "Twins+Patrick", "TyP", "TyrePlus", "UdeM", "UltraGym", "UnderGym",
    "UniFemme", "UvXpress", "UvaUva", "VGali", "VRed", "VaGa", "VellaSR", "VelvetRoses",
    "VentAcero", "VetCo", "VillaAnimal", "VillaSol", "VivaAerobús", "ViveBus", "ViveBuús",
    "VolksWagen", "WINPC's", "WeltAuto", "WeltAuto.", "WestRockers", "WildTj", "WingStop",
    "WowPizza", "XPert", "XxX", "YoMero", "ZincMaster", "ZuKsa", "cCramelo", "deMexico",
    "delAmbar", "eControl", "elMillón", "ez4U", "familia.Ramiirez", "firtsCash",
    "herrajesIgra", "iDigital", "iExplore", "iHop", "iLock", "iPistilli", "iQS", "iUDM",
    "uVicate", "¡I'iñor!", "¨Rosma", "“Victor",
    # décima tanda: marcas y nombres con mayúscula interna
    "#Era", "#FitAttitude", "#Hair", "#LaQueRikaaa", "#Pediatra", "#TacosPerrones", "&Vet",
    "'An", "'Lic.", "*Opus*", "+Básico", "+Dental", "+Display", "+Fiestas", "+Fisio",
    "+Kota", "+Lacio", "+Limpio", "+Más", "+Vidas", "+Vision", "+Vison", "+Yoga", ".Roma",
    "1Bienes", "1Morelia", "24Hrs", "2Body", "2Box", "2Drink", "2RealPeople", "2lumMotors",
    "33Ava", "3Mil", "3iYo", "43St.", "4Life", "4Press", "4Rs", "5Sur", "698Parking",
    "7BFox", "7Leguas", "9Round", "=NaTo=", "@uLa", "AAudiMex", "ABCAnalitic", "ABCentral",
    "ABMar", "ABSolute", "ABtech", "ACDelco", "ACRUMotos", "ADACreativaMx", "ADVi",
    "AEFmexico", "AIEn", "AIGInmuebles", "AKfitness", "AMSalud", "ANDRe", "ANECh",
    "ANReciclaje", "AOB1y2", "ARTQuitectura", "ATMADEVkids", "ATt&T", "AVATanz",
    "AZUmecha", "AbaMarket", "AbaNet", "AbaPlaza", "AbbaDent", "AcapellaCo", "AccesoSalud",
    "AccuLab", "AceroFertas", "AceroMax", "AcertumBank", "AcquaBios", "AcquaSec",
    "ActualSales", "ActyGym", "AcuAllende", "AcuaMatic", "AcuaSki", "AdeA", "AdeR",
    "AeroFlash", "AeroGym", "AeroMar", "AeroMexico", "AeroUnión", "AfasDream",
    "AfterCycles", "AgriBest", "AgroFerreteria", "AgroFerretería", "AgroIndustrias",
    "AgroMaxio", "AgroPark", "AgroSuiMexico", "AguAzul", "AguPotableMX", "AguaKan",
    "AguaViva", "AguasTianguis", "AgustÍn", "AhKimPech", "AiA", "Ain’A", "AirBag",
    "AirGonz", "AirLaundry", "AirTAC", "AirePAZ", "AktunChen", "AlCA", "AlDi", "AlSur",
    "AlamoSur", "AleYBeautySalon", "AlfaTec", "AlfonSo", "AlgolTecnology", "AliOli",
    "AlimentArte", "AlkimBrio", "All4Bikes", "AllSaints", "AllegroTaxi", "AlphaDog",
    "AltOlivo", "AltaBrisa", "AmEt", "AmPm", "AmbarCenter", "AmigosHAP", "AmorMio",
    "AmpUp", "AntesMeridiano", "AntojItos", "AnyTime", "AppToMx", "AprendiAmigos",
    "AquaClyva", "AquaDyp", "AquaExpress", "AquaFitness", "AquaLuna", "AquaOriente",
    "AquaOzone", "AquaPark", "AquaParty", "AquaPiscinas", "AquaPlas", "AquaSport",
    "AquaSportGYM", "AquaSteam", "AquaTerra", "AquaX", "AqualiQuim", "AquíToy", "Ar.Yes",
    "AraMar", "ArandaLab", "ArcelorMittal", "ArkiArte", "ArmyGym", "ArqCAD", "ArqStudio",
    "ArrFox", "ArtConc", "ArtDecora", "ArtPark", "ArtProp", "ArtWood", "ArteDown",
    "ArteFactory", "ArteMédica", "ArtePlastics", "ArteSano", "ArteZian", "AryAn", "AsR",
    "AsiFoods", "AsociaDOCS", "AspidPro", "AsterGo", "AstraZeneca", "AstroCity",
    "AudioNova", "AudioTech", "AutioTech", "AutoAccesorios", "AutoAliviana", "AutoBar",
    "AutoBody", "AutoBoutique", "AutoCentro", "AutoCentroDF.mx", "AutoChek", "AutoCinema",
    "AutoClimas", "AutoDetalle", "AutoDinero", "AutoDoc", "AutoEstiloNS", "AutoExotic",
    "AutoForm", "AutoHar", "AutoHotel", "AutoLata", "AutoLider", "AutoMOVO", "AutoMaya",
    "AutoMotel", "AutoMundo", "AutoNaves", "AutoPlastek", "AutoQuímicos", "AutoRediz",
    "AutoScratct", "AutoServicio", "AutoShock", "AutoSpa", "AutoSport's", "AutoSports",
    "AutoStereo", "AutoTechnik", "AutomotrizDF", "AutomotrizJimenez", "Av.Coruña",
    "Av.Huayacan", "AvanTrade", "AvivaSchool", "AxisMumdi", "AyP", "AzuPiso", "AzulBlue",
    "B.Mechanik", "B.Store", "BANSi", "BB's", "BBVABamcomer", "BBs", "BEDd", "BELENs",
    "BFGoodrich", "BFitXp", "BGraphics", "BICI&Co", "BIOe", "BIOtiquin", "BIOtiquín",
    "BIc", "BIos", "BLiTz", "BMEditores", "BMobile", "BNayar", "BPrinters", "BProject",
    "BRRrefacciones", "BTrendy", "BackStage", "BaliEquipamiento", "BallonsDeco",
    "BanBajíio", "BanJercito", "BanWire", "BarBeard", "BarBieropolis", "BarDoka's",
    "BarZa", "BarberToo", "BarraLab", "BarrerayAsociados", "BasquetBall", "BasquetBol",
    "BatteryMax", "Be.Nova", "BeGrand", "BeMusic", "BeTanz", "BeWow", "BeachClub",
    "BeachMold", "BeatForce", "BeatMoto", "BeautyBar", "BeautyForm", "BeautyHouse",
    "BeeKids", "BeefSteak", "BeerBurguer", "BeerGarden", "BeerHouse", "BegaBlast",
    "BelAir", "BelAsh", "BelQuin", "BelRos", "BenQ", "BeneLeit", "BestDay", "BestMar",
    "BetaSecurity", "BiBi", "BiC", "BiOFABRICA", "BiOborder", "BiOri", "BiYOU",
    "BiblioTEC", "BiciMaya", "BiciPuebla", "BiciUrbana", "BieNutrir", "BierKrug",
    "BigAuto", "BigBoy's", "BikeMax", "BikePad", "BikePark", "BikeXtore", "BikerGarageMx",
    "BilderSchool", "BinniBus", "BioAlei", "BioChance", "BioDent", "BioDental",
    "BioEnergy", "BioGyne", "BioKine", "BioLab", "BioMed", "BioMedical", "BioMimic",
    "BioNatural", "BioPappel", "BioZoo", "Bi’Cu’", "BlackFlag", "BlackFoxMx",
    "BlackGround", "BlockMex", "BlueNet", "BluePortt", "BlueWay", "BnB", "BoCar",
    "BoConcept", "BoDENT", "BobQuir", "BocaRiver", "BodegaAurrera", "BodyBrite",
    "BodyCare", "BodyLogic", "BodyOn", "BodyStar", "BodyWorkshop", "Bojä3D", "BolLeon",
    "BoleyBall", "BonAgua", "BonIce", "BookUp", "BordaTex", "BorgWarner", "BoricuA",
    "BosqueReal", "BoxPark", "BoyS", "BoyasDent", "BraVer", "BrakeOne", "BrandCenter",
    "BreadCo", "BrewBar", "BrewMasters", "BriOr", "Bricks4Kidz", "BridgeWay",
    "BrotherHood", "BubbaPlop", "BudLigth", "BuleBar", "BullDog", "BurgerBull",
    "BurgerCita", "BurgerHouse", "BusinessExpress", "BussinesClub", "BwhiteRoom", "ByC",
    "ByD", "ByFA", "ByMarian", "Byo.Studio", "B•Studio", "C.B.T.a.", "C.B.tis",
    "C.D.Heidi", "C.Doria", "C.Izcalli", "C.Parroquia", "C.U.UAEMex", "C.V.v", "CADental",
    "CADmuebles", "CAFÉ+miniMARKET", "CAPyS", "CARI's", "CAffe", "CB10CeroDos", "CBT'a",
    "CBTIs", "CBTiS", "CCVet", "CDentistasMX", "CDi", "CDiseño", "CDs", "CECan",
    "CECoaching", "CECyTEA", "CECyTECH", "CECyTEG", "CECyTEH", "CECyTEJ", "CECyTEM",
    "CECyTEQ", "CECyTEY", "CECyTEZ", "CECyTech", "CEDISTiendas", "CEDIs", "CEEEPoR",
    "CEIEPAv", "CEMSaD", "CEPAMyF", "CETMyN", "CFEMAtico", "CFEMatico", "CFEMático",
    "CFEmatico", "CFEmático", "CFarmacias", "CFjgyvh", "CHENTiN", "CHenchis", "CHolul",
    "CHyP", "CIByC", "CICSyH", "CIEdo", "CIICAp", "CIIHu", "CIMCo", "CIPSATrade",
    "CISTepeaca", "CInC", "CKlass", "CLOe", "CLinic", "CMFEyQ", "CMVet", "COESyP",
    "COVEICyDET", "COZCyT", "CPRMex", "CRinmuebles", "CRyNDI", "CUCh", "CUChapala",
    "CUNorte", "CUyo", "CVs", "CVv", "CaVi", "CabiDent", "CableCorp", "CacheS",
    "CafeMChin", "CafeSZito", "CafeínaMKT", "CafÉ", "Café*Bistro", "Calimaya.Estado",
    "CamaronZito", "CamposFilms", "CanMar", "CanStation", "CanZion", "CanchaFutbol",
    "CantAerte", "CantaBar", "CantaPiedra", "CapitaLife", "CarBoss", "CarMatch", "CarPits",
    "CarSaaPa", "CarShop", "CarSofy", "CarSolutions", "CarSpa", "CarU", "CarWashZone",
    "CarbuCentro", "CarbuGas", "CardioCare", "CardioCheck", "CardioClinic", "CargaFacilEV",
    "CargoLive", "CarmenSerdán", "CarneEncanto", "CarneVino", "CarnesMart",
    "CarrisalesGama", "CartoData", "CartoImagen", "CasAzul", "Casa.Union", "CasaBlanca",
    "CasaMagna", "CasaMar", "CasaMexilio", "CastleClean", "CatDog", "CauSCe", "Cd.Valles",
    "CeCoFam", "CeDeGS", "CeDehC", "CeDis", "CeFiVet", "CeFor", "CeMeGo", "CeMuA",
    "CeNeNe", "CeReSo", "CeX", "CeaP", "CecyTeg", "CenDI", "CenterWash", "CentroAmericana",
    "CentroCity", "CentroGeo", "CeoDent", "CeraWax", "CerrajeriaMolina", "CerveFrio",
    "CerveFrío", "ChacBolay", "CharolaPet", "CheChen", "Chely'S", "ChemLogis", "ChiChilo",
    "ChiGua", "ChiMex", "Chiapas.Mex.", "ChickenGo", "ChiiAlitas", "ChikiCole",
    "ChilangoEshop", "ChilaquilLotas", "ChilliBurger", "ChilpaFlautas", "ChinisBar",
    "ChocheMan", "ChuChi", "ChucK42", "ChungFu", "CiBanco", "CiC", "CiTeC", "CiberK7",
    "CiberKing", "CiberMania", "CiberPapeleria", "CiberTec", "CitiBanamez", "CitiLomas",
    "CitoClinic", "CitoMayo", "CityBanamex", "CityBike", "CityBlinds", "CityBus",
    "CityDerm", "CityExpress", "CityMarket", "CityMax", "CityPC.mx", "CitySafe",
    "CitySolution", "CityTowers", "CityVet", "CleanBacter", "CleanCar",
    "CleanIQ", "CleanXpert", "ClickBalance", "CliniK", "CliniLab", "ClinicSpa", "ClipU",
    "CliquealoMx", "ClisDent", "ClonStore", "CloudCity", "Co.Crea", "CoClinic", "CoCoMEX",
    "CoDa", "CoEficiente", "CoForense", "CoLab", "CoPerfyL", "Cocina+Arte", "CocoAventura",
    "CodeNet", "CodiEmpaques", "CoffeeTime", "Col.Yucatan", "ColegioValle",
    "CollisionCenter", "ColoProctología", "ColomboMexican", "Colonial;Motul", "ColorPrint",
    "ComCenters", "ComSustenta", "ComeMar", "ComerGDL", "ComerNet", "ComicX", "CompuOkey",
    "CompuServicios", "CompuShop", "CompuSoluciones", "CompuplayaMx", "ConAcento",
    "ConCientizArte", "ConPlott", "ConRadMed", "ConSentido", "ConSerTA", "ConTeyor",
    "Concept2Win", "ConceptOne", "ConduMex", "ConstruAlcalde", "ConstruAvaluos",
    "ConstruLara", "ConstruPlaza", "ContiService", "ContiTech", "CooperStandard",
    "CooraCoora", "CopiCentro", "CopiPlaya", "CopyFast", "CopyMex", "CopyPuebla",
    "Cordoba+Lab", "CorpoDerma", "CorpoGAS", "CorpoGas", "CorpoNetwork", "CorporeTotal",
    "CosmetiLab", "CosmoDent", "CostaBaja", "CostuMatic", "CostuSastreria", "CoworkInn",
    "Coyuca.Regional", "CreaRobots", "CredivalePuebla", "CreeA", "CreeSer", "CremerÍa",
    "CremiCarnes", "CrisKevin", "CrisVal", "CristAlum", "CristaCurva", "CristaFáci",
    "CristaFácil", "CristaMundo", "CritiQ", "CrossFitTSL", "CrossGym", "CrossHit",
    "CrujiPollo", "CryoINFRA", "CryoInfra", "CuYDi", "CuautiPark", "CuautiPark2",
    "CuboTres", "CuiDerma", "CustomAir", "CustombInk", "Customs&MMMG", "CuÑaDo", "CyA",
    "CyC", "CyCESA", "CyFTA", "CyG", "CyN", "CyPlus", "CybeRaptor", "CyberCoffee",
    "CyberDream", "CyberMac", "CyberPaint", "CyberPower", "D'Paul", "D.Henaro", "D.Omar",
    "DACSyH", "DAries", "DCMi", "DCapello", "DCar", "DCyTIC", "DDental", "DENTito",
    "DGDRMySG", "DGJEdoMéx", "DIQUISAs", "DITCo", "DIf", "DIv.", "DJ's", "DLuxe", "DMTax",
    "DMartínez", "DOG’Shop", "DRiV", "DYenifer", "D`Bruno", "DaFlore", "DaTe", "DaVinci",
    "DaVinci's", "DaeHap", "DanCam", "DanO's", "Dance2Estilo", "DanyBoy", "DanzBallet",
    "DanzCo", "DarckPhone", "DataCenter", "DataRecovery", "DataShield", "DayVasos",
    "DayaZ", "Da´Vinci", "DdS", "DeChiapas", "DeCima", "DeFrut", "DeGustar", "DeLeña",
    "DeLiz", "DeMi", "DePeli", "DeQueBuzz", "DeRMaDa", "DealershopMX", "DecorArt",
    "DecorArte", "DekoraVinyl", "DelSordo", "DeliPizza", "DeliRox", "DenArT", "DenMaya",
    "DentShine", "DentaLuma", "DentaMedic", "DentalCast", "DentalFit", "DentalTen",
    "DentalTour", "DentalXperts", "DentiClean", "DentoMed", "DentoMedical", "DentoMetric",
    "DentyMax", "DentySpa", "DepilArt", "DepilHindú", "DepilSeda", "DermaCenter",
    "DermaClinic", "DermaDent", "DermaEdén", "Desarrollo.Integral", "DestreZas",
    "DetailBox", "DetonArte", "DevCore", "Dhory&Jesus", "DiCarle", "DiCentral", "DiDi",
    "DiGas", "DiGraf", "DiPTA", "DiQV", "DiagnoLab", "DiagnosticoRT", "Diamante+Toreo",
    "DianLui", "DidiFood", "DieselMax", "DifiCAT", "DigiArte", "DigiPhoto", "DigitaGama",
    "DinamicKids", "DioMed", "DisXII", "DiseñoAká", "DisplayArt", "DistrimedGI",
    "DistritoPodal", "DivertiPekes", "DiéselMax", "DnTaL+", "DoKwan", "DoLcE", "DobleErre",
    "DobleM", "Doc.Beatriz", "Doc.Ramon", "DocSolutions", "DoceCuarenta", "DoctorMac",
    "DogCenter", "DogSpot", "DogTor", "DonJuan", "DongFeng", "DoryMar", "Dos3Dos",
    "Dos:Veinte", "DoubleTree", "DownTown", "Dr.Adrian", "Dr.Arturo", "Dr.Carlo",
    "Dr.Daniel", "Dr.Eduardo", "Dr.José", "Dr.Lupercio", "Dr.Maleny", "Dr.Miguel",
    "Dr.Octavio", "Dr.Pineda", "Dr.Ricarte", "Dr.Salvador", "Dr.TellezJacobo", "Dr.Victor",
    "DrEO", "Dra.Gutiérrez", "Dra.Liliana", "Dra.Marisol", "Dra.Mitzi", "Dra.Reyna",
    "DragonFly", "DrakiShop", "DraxlmIer", "DriB", "DryClean", "DuPont", "DulceSitio",
    "DulceriaMaVi", "DuraCal", "DuraMil", "DyA", "DyPAQ", "D´Carlo", "D´Carton",
    "D´Ellegance", "D´Estrella", "D´Fatima", "D´Joel", "D´Karla", "D´Luz", "D’Angel",
    "D’Angeles", "D’Arana", "D’Armando", "D’Birrias", "D’Cars", "D’Lagourmet", "D’Leann",
    "D’Leos", "D’Liz", "D’Loris", "D’Lucca", "D’Magno", "D’Manuel", "D’Monium", "D’Paul",
    "D’Religiosos", "D’Tirsso", "E.S.T.No.", "E.Zapata", "EBus", "EC1331Manejo",
    "ECOPlaza", "EDEgym", "EESuX", "EEsSY", "EGlobal", "ELEdental", "ENCiT", "EPaD",
    "EQ.MED.com.mx.", "ERCyG", "EVstación", "EZflow", "EasyBroker", "EcoBolsas", "EcoFam",
    "EcoForce", "EcoLavado", "EcoPanda", "EcoPark", "EcoPartes", "EcoPet", "EcoPlus+",
    "EcoServ", "EcoTienda", "EcoTurístico", "EcoWeb", "EconoAhorro", "EconoMax",
    "Edo.Mex.", "EdoMex", "EdoMéx", "EduCrea", "EduLyncs", "EduMac", "EduYari", "EhMedia",
    "Ei2Media", "ElVA", "El_K@fe", "ElecZion", "ElectroMecánico",
    "Electrónica.Laboratorio", "Elevenine®️MOTO", "EmPack", "EmpakaTodo", "EmyFlor",
    "EnCANTO", "EnConjunto", "EnCuadro", "EnMexpe", "EnRacletados", "EnTalla", "EnerMax",
    "EngoMex", "EniNetworks", "EnlaceVida", "EnsalaFrut", "EnvioExpress", "EnvioShop",
    "EnviosRapi", "EnvÍoShop", "ErgoSolar", "EsTragon", "EsVEL", "Esc.Prim.",
    "Esc.Prim.Urb.Fed", "Esc.Primaria", "Esc.Sec.Técnica", "EscoWill", "EstacionaCentro",
    "EstacionamientoPracti", "EsteriMedicDm", "EstetiCar", "EsteticDent", "EstiloDF",
    "EtherMe", "EtiRoch", "EuWe", "Euro+Ten", "EuroAcabados", "EuroAlemana",
    "EuroAmericano", "EuroDream", "EuroHotel", "EuroIvan", "EuroLine", "EuroLingua",
    "EuroMuebles", "EuroPub", "EuroSport", "EuroStar", "EuroSuites", "Eurococinas+Closets",
    "EustOil", "EvGateway", "ExBaris", "ExHacienda", "ExaDent", "ExaKta", "ExpoCenter",
    "ExpoPlaza", "ExpoReforma", "ExpresArte", "ExpressArte", "ExtMet", "ExtruPlastic",
    "ExxonMobil", "EyB", "EyE", "EzManufacturing", "E’Kabel", "FARMAlive", "FCPyS",
    "FCQeI", "FDSi", "FDs", "FFyL", "FHLogistic", "FIsioterapia", "FLama", "FMVyZ",
    "FOCiR", "FaSaAl", "FajaR2", "FamilyLabs", "FangoMud", "FareT", "FarmAmigo",
    "FarmAnimals", "Farma+Generics", "FarmaConsulta", "FarmaCopilco", "FarmaCosmetic",
    "FarmaDepot", "FarmaElite", "FarmaFe", "FarmaGI", "FarmaGen", "FarmaHouse", "FarmaLab",
    "FarmaMIA", "FarmaMayoreo", "FarmaMed", "FarmaMedical", "FarmaMedico", "FarmaPronto",
    "FarmaRed", "FarmaStar", "FarmaVeZa", "FarmaVision", "FarmaVita",
    "FarmaciaGuadalajara", "FarmaciaS", "FastFix", "FastTrack", "FatMe", "FeSantaFe",
    "FerBarberShop", "FercheGas", "FerrElivanEli", "FerrIndox", "FerreAllan",
    "FerreAzteca", "FerreCanCun", "FerreGantex", "FerreGarrifo", "FerreHome", "FerreJhony",
    "FerreMar", "FerreMart", "FerreMateriales", "FerreMetal", "FerreOxígeno", "FerreSayer",
    "FerreTerwogt", "FerreVal", "FerroAcero", "FerroArte", "FerroMetalica",
    "FerroPacifico", "FesC", "FestyNav", "FibraMex", "FibreMex", "FidoVet",
    "FifteenStudio", "FinBe", "FinComun", "FindMed", "FirCorner", "FireHouse", "FirmAuto",
    "FirsrCash", "FishCare", "FisiArte", "FisiEc", "FisiQro", "FisioActiv", "FisioBalance",
    "FisioBat", "FisioBere", "FisioCoyuya", "FisioDAG", "FisioKynei", "FisioML",
    "FisioMed", "FisioSport", "FisiokineC", "FisoLive", "Fit&Fat", "Fit4Fun",
    "FitAttitude", "FitBeat", "FitFace", "FitLand", "FitLovers", "FitPlus", "FitSpa",
    "FitZone", "FixData", "FlagFut", "FlorStar", "FloriShop", "FlowPack", "FlowSuites",
    "FlyAcross", "FoodMarket", "FoodShop", "FoodTruck", "ForUs", "ForkFlock",
    "FotoBoutique", "FotoImagen", "FotoSíntesis", "FotoXpress", "FourLevel", "FourLever",
    "FraVEO", "FranChivis", "FranFlo", "FrenoSpcialista", "FresArte", "FresKo", "FreshSon",
    "FreshSpot", "FreshZona", "Fronteras.Org", "FrutRobles", "FuchoStampa", "FumiInnova",
    "FunBalloon", "FuryKraken", "FusionTextil", "FusiónPro", "FutBol", "FutCenter",
    "FutRapido", "FyCA", "FyCSA", "FyR", "G.Murillo", "GBNetworks", "GCare", "GDental",
    "GForestal", "GIh", "GJLAsesores", "GLAdiador", "GLOSALmx", "GNVexpress", "GOenergy",
    "GOmar", "GOmart", "GPScontrol", "GSStEEl", "GSl", "GaCor", "GaHouse", "GamGo",
    "GamaLab", "GamesStore", "GanoLife", "GaryChoc", "GasEco", "GaseMex", "GasoLider",
    "GasoMax", "GasoTech", "GastroArt", "GatoPez", "GeLMANÍA", "GeNI", "GePetto", "GeekIT",
    "GenFarma", "GeoVillas", "GiGi", "GigNet", "GilRoy", "GinUps", "GineMed", "GlamourOso",
    "GlaxoSmithKline", "GlobalChef", "GlobalVet", "GloboMagic", "GoBlu", "GoFem", "GoFlex",
    "GoFox", "GoGhlan", "GoKarts", "GoMart", "GoPrint", "GoZen", "GobSoft", "GojuKan",
    "GonzAvila", "GooMotos", "GoodYear", "GordiGuapos", "GordiLokos", "GoroLab.Mx",
    "GraFreaks", "GrafiticoArte&", "Gral.Ignacio", "GranD", "GrandOptica", "GraphicNautas",
    "GreenCenter", "GreenMar", "GreenRiver", "GresVanni", "GroomRoom", "GruVer",
    "Grupo.Roca", "GrupoCTP", "GrupoMerza", "GrupoSmart", "GrünPark", "GuCe", "GuadalJara",
    "GuardaBox", "GuardaCar", "GuauPETones", "GurúRojo", "GyA", "GyC", "GyG", "GyMan",
    "GyneMID", "H.Ayuntamiento", "HEco", "HHGroup", "HPlazaMirador", "HVCh", "HaMashíaj",
    "HabitAnimal", "HaciendCenote", "HairCut", "HairDo", "HairKut", "HamburNeza's",
    "HanMooKwan", "HandBar&More", "HangAri", "HangOut", "HannaH", "HannaYoga", "HappyLive",
    "HayGroup", "HeVa", "HelaDrunk", "HeliDent", "HeliDerma", "HellermannTYton",
    "HellsDragonsCustomDesing", "HemUr", "HerroZinc", "HiDoc", "HidroShop.mx", "HighNet",
    "HiperTaco", "Hit&Go", "HitOShi", "HojedaSA", "HolaOso", "HomeGreen", "HortiGen",
    "HosPet", "HospetAll", "HuaraYorch", "HubLab", "HueHuetoca", "HumEmi", "HunterDouglas",
    "HyC", "HyD", "HyP", "HyRCel", "Hydra+Fotografia", "I.C.Bautista", "ICI.Príncipe",
    "ICSHu", "ICSa", "ICorp", "IDKideasydetalles", "IFull", "IGareg", "IIi", "IKi",
    "IMFAPSI_Atención", "IMille", "INBIOMEDyC", "INDIe", "INTERProtección", "INUvet",
    "INk", "INyES", "IQChem", "IQsec", "ISSEMyM", "ISSSTEstancias", "ISSSTehuixtla",
    "IShop", "IStay", "ITAIPue", "ITBoca", "ITSPe", "ITVer", "ITek", "IXEizzi",
    "IberoStar", "IceGlu", "IdealDent", "IderTintaMX", "IirsAcero", "Ima3D", "ImpreSellos",
    "ImpressLine", "ImpulsandoT", "In.Dental", "InBalloon", "InBev", "InCassa", "InDRE",
    "InHouse", "InPro", "InSoRe", "InSoft", "InSpace", "InTeck", "IncisoKuatro",
    "IncluRadio", "IncubaMás", "Incógnita.Ropa.Calzado", "IndustriaI",
    "IndustrialHidraulico", "InfantilMgSc.", "IngeGraphic", "InlK", "InnovacionDental",
    "InovaDental", "InstruMor", "InsurNorte", "IntegrARA", "InterArtec", "InterCity",
    "InterContinental", "InterDecor", "InterDomicilio", "InterKali", "InterKlozet",
    "InterMédica", "InterNET", "InterPark", "InterbeautyMx", "IntouchCX", "IntraLasik",
    "InverCap", "IonoLab", "IraquÍ", "IronCars", "IsDent.", "IvAe", "IxU", "IztaFest",
    "J&TExpress", "J.Guadalupe", "J.Ibarra", "J.Karl", "J.P.inglobal", "J.Towers",
    "JBTecnics", "JCBAzteca", "JCTouchMassage", "JCar", "JDario", "JIREHParroquia", "JIlo",
    "JJStudio", "JJlechonamx", "JLagonz", "JMdental", "JNarros", "JOi", "JTechnology",
    "Ja&Te", "JaSa", "JacDan", "JazzUV", "JeHerza", "JeriComercial", "JesaL", "JessLou",
    "JesuCristo", "JoSaVa.", "Joe’S", "JorlinkMex", "JoysonQuin", "JuMa", "JuanDiego",
    "JuanMa", "JuanPabloton", "JuanPi", "JugoMex", "JugueToys", "JyG", "JyH", "JyT",
    "KDDigital", "KFresukon", "KIosko", "KLdito", "KPetrom", "KTMex", "KUARIs", "KantarEs",
    "KappoAI", "Kary’Z", "Ka´An", "Ka’Naab", "KeKarreta", "KeTaco", "KeePer", "KeraKoko",
    "KeraLab", "KiDOC!", "KichenAid", "KicknFly", "KidZania", "Kids&Us", "KidsIntegra",
    "KinTzo", "KinderCan", "KinderHouse", "KineCenter", "KiosKo", "KitchenBar", "KlarWash",
    "KlassCo", "KokorobyJC", "KoruMid", "KrawPets", "KrispyKreme", "KualiDigital",
    "KumKun", "KungPao", "KínderCET", "LATINta", "LCare", "LIbrería", "La.Reforma",
    "LaBotika", "LaGo", "LaLoma", "LaMari", "LaMojarra", "LaOdent", "LaPaLaPa", "LaRaza",
    "LaRomaRecords", "LaRousse", "LaV", "LabCel", "LabDiaC", "LabMas", "LaboDigital",
    "LaboratorioJenner", "LaminasAcrilicosDomos.com.mx", "LanDog", "LancetaHG", "LandStar",
    "LapTown", "LaptopMexico", "LareDent", "LaserLine", "LaserProSurgery", "LatPerz",
    "LatReach", "LavaConCiencia", "LavaExpress", "LavaFast", "LavaListo", "LavaMAQ",
    "LavaPractic", "LavaSuamy", "LavadoPorEncargo.com", "LdeM", "LeCaroz", "LeChic",
    "LeFlore", "LeGrand", "LePib", "LeQuc", "LeadMex", "LecheKids", "LeeActiva", "LeoReg",
    "LermaUgalde", "LesMoy", "LesSens", "LiMon", "Lic.Agustin", "Lic.Luz", "LiderPlast",
    "LifeBeau", "LifeCap", "LifeFit", "LifeLight", "LifeStyle", "LightVent", "LiliRo",
    "LimCar", "LimaLama", "LindaVista", "LionCore", "LiteOn", "LithoGrafics", "LitroGas",
    "LittleFriends", "LiveAqua", "LiveNat", "Livin’Trendy", "LizaraBlinds", "LizardiG",
    "LlacAre", "LlanTEC", "LlantaRemate", "LnW", "LoVet", "LoboBici", "Log&Mex",
    "LogiPack", "LogisALL", "LokoToys", "LolTun", "Lore’N", "Los.Primos", "LoveUK",
    "LovsMrc", "LuAgo", "LuBa", "LubriContacto", "LuckyCash", "LulaBela", "LunaSol",
    "LupesBBQ", "LyM", "L’Ostería", "L’Ostia", "L’Ôtel", "M.Ponce", "M.Ruiz",
    "M.i.Collection", "M3Alfa", "MAMAcheck", "MASTERGol", "MAcCel", "MCocinas", "MDent",
    "MDreieck", "MEDsports", "MEGAshoes", "MFranco", "MIchoacán", "MIke's", "MIllenium",
    "MIscelanea", "MIxhuca", "MMobile.mx", "MOViGO", "MSyE", "MTBike", "MUMBii", "MVegano",
    "MVergara", "MWSoftware", "MXcross", "Ma.Luisa", "MaArDi.", "MaCSA", "MaCa", "MaCrepe",
    "MaDental", "MaJo", "MaLu", "MaRios", "MaYERLI", "MabaGas", "MacClean", "MacDermid",
    "MacDonell", "MacFix", "MacGrawHill", "MacLuis", "MacPlan", "MacSale", "MacTako",
    "MacWorkshop", "MacroPrint", "MacroSigns", "MagNil's", "MaggieStudio", "MagnoGraf",
    "MakeUp", "MakerDESIGN", "MakerMex", "MaltaCleyton", "MamaLupita", "MamboCafé",
    "ManiFit", "ManiNails", "Mann+Hummel", "MaquillARTE", "MarYet", "MariMorena",
    "MariaDela", "MarieCurie", "MarieSpa", "MarqCō", "MarqueCity", "Mart.Co", "MartíOulet",
    "MaryFer", "MaryPaz", "MaryTere", "MasAir", "MasCota", "MasLuz", "MasNegocio",
    "MasaPan", "MasandRe", "MasterClean", "MatSa", "MavaTea", "MaxFuel", "MaxGo",
    "MaxIntimo", "MaxStore", "MaxiCarne", "MaxiEventos", "MaxiGas", "MayHer", "MayaBurger",
    "MayaKoba", "MayorCorpus", "McAguirre", "McAllen", "McArthy's", "McAuliffe", "McCabe",
    "McCann", "McCarthy´s", "McCarthy’s", "McCarty’s", "McDermott", "McDonal's",
    "McDonald", "McDonald’s", "McFredy", "McKlein", "McLaren", "McQueen", "MeCani", "MeLi",
    "MeM", "MeMoldeas", "MecaBots", "MedHaus", "MedPlaza", "MedTrans", "MediCal",
    "MediCard", "MediCenter", "MediCentro", "MediCoatza", "MediDent", "MediDerma",
    "MediEsthetic", "MediGama", "MediKal", "MediLab", "MediMac", "MediMet", "MediPet",
    "MediValle", "MediVet", "MediYoga", "MediaBrands", "MedicAdvance", "MedicFarm",
    "MedicalCenter", "MedicineDepot", "MedikWhite", "MeetIn", "MegAcero", "MegaAcero",
    "MegaBodega", "MegaByte", "MegaClean", "MegaFerreAceros", "MegaGraphics",
    "MegaMedia", "MegaSur", "MegaTaco", "MejiCar", "MemoriaX", "MerKsol", "MercaPiel",
    "MercadoLibre", "MeriMoto", "MeriThai", "MerkAcero", "MetCar", "MetLife", "MetYou",
    "MetalCar", "MetalSol", "MetoKote", "MetrikaLAB", "MetroCarrier", "MexAmerik",
    "MexLife", "MexPost", "MexStorage", "MexTur", "MexiBus", "MexiBús", "MexiFrutas",
    "MexiPC", "MexidentAL", "MfB", "MiB", "MiBIMBO", "MiBici", "MiBodega", "MiCRO",
    "MiMoto", "MiPez", "MiSUMi", "MiTakate", "MickFra", "MicroParque", "MicroPrime",
    "MicroTeatro", "MiniCooper", "MiniLab", "MiniSuites", "MiniSuper", "MiniSúper",
    "MiraMon", "MirivaShop", "MisBrackets.mx", "MisMezcales", "Misc.Arbolito", "Misc.Las",
    "MisceláneaJiaral", "MissInk", "MitsuMotors", "MjL", "Mo&Mo", "MoBary", "MoShop",
    "MobileStudio", "MobliBar", "ModaParisina", "ModaSuelas", "ModaTelas", "ModelHogar",
    "MolyCop", "MonArt", "MonByHotels", "MoneyGram", "MoniAyuda", "MontDent",
    "MontPellier", "MonteAlban", "MonteAlto", "MonteCarlo", "MonteVasco", "MoonSun",
    "MotoCool", "MotoDogRacing", "MotoKart", "MotoMorfosis", "MotoPlan",
    "MotoRefaccionaria", "MotoServicio", "MotoStation", "MotolinÍa", "MotorKar",
    "MotorNation", "MotorParts", "MotorSport", "MototallerFF", "Mr.Pulgas", "Mr.Ranch",
    "MrJeff", "MrToys", "MultiFarmacias", "MultiGenéricos", "MultiMedik", "MultiMédica",
    "MultiOficinas", "MultiOutlet", "MultiPark", "MultiPlaza", "MultiTech", "MultiTours",
    "MunaHouse", "MundiFlor", "MundoSolar", "MyAco", "MyCoffeeBox", "MyM", "MyN",
    "MySiluete", "MySolution", "MyVida", "MéxDF", "MéxicoUnido", "México–Cuba", "MôGU",
    "NAbucos", "NBCUniversal", "NEOmexicana", "NEOpeques", "NRArtistas", "NTLink", "NaIl",
    "NaanDanJain", "NaiLashes&BarberTattoo", "NailSpa", "NailStudio", "NailsBar",
    "NanaVida", "NanoDepot", "NarMX", "NatGas", "NaturAbey", "NaturAgua", "NaturArt",
    "NaturalSlim", "NatureSweet", "NedMex", "NeoMasterSistem", "Net2Alliance", "NetWey",
    "NeuUni", "NeuroBaby", "NeuroPsic", "NewCar", "NewGali", "NewroSpine", "NextSpace",
    "Nezahualcoyotl.Edomex", "NeztSleep.com", "NiEVE", "NicteHa", "NieriK", "NitroCar",
    "NitroGas", "NoiZonE", "NomadHaus", "NonSolo", "NoriaTlaxcala", "NorteSur", "NovAuto",
    "NovaCloud", "NovaDent", "NovaFit", "NuevaYucalpetén", "NutriAlba", "NutriClub",
    "NutriLunch", "NutriM", "NutriMid", "NutriScienza", "NutriSport", "NutriVida",
    "NutríMedic", "N’Go", "OCo", "OFIyDIS", "OIficinas", "OLGF+Asociados", "OLayh",
    "OLindo", "ORO's", "OReily", "OUTLET:Maquinaria", "OaxacAquí", "OaxtepeGrill",
    "ObeMedic", "OceanLeader", "OdA", "OdM", "OdeM", "OdontoLike", "OdontoMedica",
    "OdontoSpa", "OfiPlan", "OfiRegistro", "OftalVet", "OilServ", "OjoCaliente",
    "OkyPrint", "OmMassage", "OmRadio", "OmaetYoga", "OmarCtz", "One&Only", "One1Cell",
    "OnlyJann", "OnáSurá", "OpenHouseYucatan", "OpenStor", "OperQuim", "OptaGas",
    "OptiCenter", "OptiSoft", "OpticaV'Luz", "OrB", "OrVar", "OrganiCalli", "OrthinLab",
    "OrthoCity", "OrthoClean", "OrthoDentStudio", "OrthoDentalClean", "OrtoCRED",
    "OrtoDental", "OrtoGdl", "OrtoPlus", "OrtoTec", "OrtosSur", "OutLet", "OxiAd",
    "OxiExpress", "OxiFuel", "OximedicalMid", "OxxO", "OzKar", "O´Donnell", "O´Hervanario",
    "O´Horán", "O´One´Ex", "O´Reilly", "O’Donnell", "O’Farril", "O’Hervanario", "O’Tulum",
    "P.K.Co", "PC'Smart", "PCDigital", "PCs", "PCyTec", "PEPE's", "PFive", "PG.com",
    "PIBiL", "PITTs", "PIYAMEDIC.mx", "PIchis", "PIta", "PORKarnitas", "POe", "PP's",
    "PPAuto", "PRODuCTION", "PROSi", "PaK", "PaTomar", "PackMail", "PackSystem",
    "PacoPollo", "PadelWin", "PakMail", "PalmaR", "Pan:Am", "PanAmericano", "PanMex",
    "PanRoll", "PandaAi", "PanelRey", "PapaCono", "PaquetExpress", "PaqueteExpress",
    "ParkPlaza", "ParqueR", "ParriPollo", "PartyLand", "PatoNido", "PavyMaq", "PcManía",
    "PdV", "PeeKaBoo", "PegaBlock", "PekeShoes", "PeluDog", "PerFlo", "PeriPlaza",
    "PeriSeis", "PerioDent", "PerioDentic", "PescaMaz", "Pet&Race", "PetCamp", "PetCan",
    "PetCenter", "PetCorner", "PetEat", "PetFriends", "PetGround", "PetLove", "PetOne",
    "PetPaws", "PetWorld", "PetYou", "PetZub", "PetirrojoAzul", "PetitMALL", "PetroFer",
    "PetroFigues", "PetroFuels", "PetroGas", "PetroLAB", "PetroPacific", "PetroQuimica",
    "PetroTech", "PetroWax", "PetsFRIENDS", "PezVaca", "PhD", "PharmaFrigo", "PharmaMx",
    "PhotoXperience", "PhysioCare", "PhysioSport", "Pi330OS", "PiLARES", "Pick&Go",
    "PielMedica", "Piik’L", "PimPom", "PinQro", "PinUp", "PintaUñas", "PintoLux",
    "PioCare", "PitahayaMx", "PizzaDogs", "PizzariaEl", "PizzánChela", "PkCity:",
    "PlaSalud", "PlanB", "PlanchaTop", "PlancnXpress", "PlantAgro", "PlantCo.",
    "PlastIndus", "PlastiGlas", "PlastiQuick", "PlasticosReich", "PlayStation", "PlusGas",
    "PoKe", "PodoMédica", "PodoSalud", "PodyTec", "PokTa", "PoliAcero", "PoliAceros",
    "PoliPop", "PonchitosWings", "PonteVedra", "PopTravel", "PopoPark", "PortoFino",
    "PortoGama", "PotoGAS", "PotoGas", "PowerAde", "PowerHouse", "PowerSeal", "PozoHondo",
    "PractiPlaza", "PreQ", "PreUniversitaria", "PreVet", "PreciTools", "PrepaAbierta",
    "PrepaBUAP", "PrepaTEC", "PrestaFacil", "PrestaFácil", "PrestoCash", "PreviRed",
    "PriceTravel", "Prim..Urb", "PrimoSigns", "PrintDuo", "PrintPro", "PrintRoom",
    "PrivMendozaCap", "Pro+Salud", "ProAudio", "ProCasa", "ProColor", "ProDental",
    "ProEmpleo", "ProEpta", "ProFact", "ProFoto", "ProFrut", "ProGeniery", "ProLaser",
    "ProMedical", "ProModa", "ProMédica", "ProNopVal", "ProPiel", "ProPisos", "ProPlaSA",
    "ProProm", "ProSalud", "ProSportClinica", "ProSquash", "ProTenis", "ProTrans",
    "ProZATI.com", "ProceSAR", "ProfeBurguer", "Profra.Julieta", "Prol.Paseo",
    "PromoHogares", "PromoNova", "PromoOpción", "PromoPlast", "PromoSoluciones",
    "ProtoInk", "PsiConsultorio", "PsicoArte", "PsicoMed", "PuchiPollo", "PueblaMed",
    "PumaBus", "PuntOlivo", "PuntoComcentro", "PuraBateria", "PureHealth", "PwC", "PyM",
    "PyV", "PyroSmart", "Q.Roo", "QBola", "QGas", "QMedical", "QRObus", "QRoo", "QiFit",
    "QroBus", "QroBús", "QroParks", "QuadGraphics", "QualaMex", "QuantumMX", "QuePez!",
    "QuePharma", "QueenpoolQ", "QueretaroII", "QuickBox", "QuickGas", "QuinMart",
    "QuiroDerm", "QuiroInka", "QuiroTapeSport", "QuiruShop", "QuirurgicaLas",
    "QuitanaRooHoy", "R.Esmeralda", "RCshooting", "RED&Wash", "RHPositivo", "RIEs", "RIca",
    "RMedica", "ROMediCAS", "RSmotoworks", "RadioBase", "RadioBridgecom", "RadioFormula",
    "RadioShack", "RadioShak", "RadioTecnico", "RafaelLote", "RamVal", "RamíreZ",
    "RanaMix", "RapiAuto", "RaspaDon", "RaulMg", "Re.Veshje", "ReDeCoM", "ReGeNeRaTe",
    "ReMar", "RePlay", "ReVital", "RealTruck", "RecPlay", "RecintoFuneral", "RedBox",
    "RedFox", "RedHogar", "RedMetro", "RedPack", "RedPc", "RedPetrOil", "RedPolar",
    "RedSunFarms", "RedyCom", "RegioBurguer", "RegioCentro", "RehabiMÁS", "RehabilitaZone",
    "RemoMotos", "RendiAhorro", "RenovArte", "RentaMaq", "Repara.Aspiradoras",
    "RescatArte", "ResguardRent", "RessJube", "RestBar", "RetGO", "ReyAr", "ReyBer",
    "Rich´S", "RigOff", "RiquiCute", "RisiBisi", "RiverEsco", "RiveraMargarita", "RoA",
    "RoLls", "RobMar", "RockFit", "RockSport", "RojaMexicana", "RomaClean", "RomaPets",
    "Roma•Condesa", "RossMedical", "RowinGym", "RuGu's", "Ruiz’Señor", "Run4You", "RunCar",
    "RunningDay17", "RyO", "RyR", "RyZen", "RíoCutzamala", "S.A.De", "S.A.deC.V.",
    "SAGInoMiya", "SAPyS", "SASUPeN", "SAcosmetics", "SAyDI", "SECyBS", "SFit", "SIGman",
    "SIMyT", "SIRAa", "SITATyR", "SJRyTV", "SKalam", "SMARTdental", "SMeO", "SONBurros",
    "STyM", "SUAyED", "SUTUdeG", "SUkha", "SWComputadoras", "SaDu", "SaJu", "SaMoVi",
    "SaNa", "SaRa", "SaRu", "SaS", "SaSo", "SaboresMéxico", "SabroPan", "SacroMonte",
    "Sadentis3D", "SafeGas", "SafetyFixMexico", "SalBralife", "SalaUno", "SaladBowl",
    "SaleVale", "SalonJardin", "SaluDent", "SaludDent", "SanDo", "SanGus", "SanJuan",
    "SanMonero", "SanRemo", "SanaVet", "SantaCarmen", "SantaMaría", "SantaTere",
    "SantiBurguer", "SantéMedics", "SanyQuim", "SarX", "SaraPez", "SatNam", "SePoMex",
    "SeaFood", "Sec.Gral.", "Sec.Tec.", "SecundarIa", "SeedCare", "SefPro", "SegurCaixa",
    "Seguritek.ORG", "SeisDoce", "SellaSilicones", "SelloGrafic", "SensAudición",
    "Sequoya.MX", "SergLezama", "SeriTransfer", "Serv.Aurimotriz", "Serv.Autimotriz",
    "ServiCar", "ServiCompu", "ServiFácil", "ServiGas", "ServiGruas", "ServiHome",
    "ServiMed", "ServiMerc", "ServiSNTE", "ServiStar", "ServiSuajes", "ServiTurbo",
    "ServicePro", "SevenEleven", "SexynLazy", "ShangriLa", "SharkTank", "SheIn",
    "ShineSpeed", "ShortGo", "SiExpress", "SiIIGMA", "SiMex", "SiNow", "SiT", "SicFix",
    "SigloXXI", "SikaCenter", "SilCer", "SilverBack", "SilverFarma", "SilverPlastic",
    "SimiLab", "SimpleMathMX", "SisAAE", "SitWell", "SiteOne", "SkatePark",
    "SkillGymnastic", "SkimoS", "SkinClinic", "SkipDance", "SkyAlert", "SkyDive",
    "SkyLife", "SkyReef", "SmarTicket", "SmartClean", "SmartGas", "SmartMexico",
    "SmartMuscle", "SmartPhone", "SmartTech", "SmartWash", "SmartWatch", "SmatFix",
    "SmileDent", "SmileOK", "SmileUp", "SnapFitness", "SoWash", "SodaCity", "SolarCenter",
    "SoloAutos", "SolucionesInmediatas", "SolutecC", "SoniGAS", "SoniGas", "SonriDent",
    "SonriDura", "SonriWow", "SoportLine", "SorryMon", "SoulStudio", "SouthPeak",
    "Spa&BodyCare", "SpaBling", "SpaKan", "SpaMotor", "Space.TB", "SpaceiT",
    "SpacioVisual", "SparTacos", "SparaTi", "SpeeDee", "SpeedShop", "SpeedWash",
    "SpeedyBee", "SpielGruppe", "SportGol", "SportKines", "SportSmart", "SportWear",
    "SportiveMed", "SportsWorld", "SpotCar", "SrPlomero", "Sta.Fe.", "Star*Wash",
    "StarClass", "StarFix", "StarGym", "StarMédica", "StarTv", "StartFit", "StartupLab",
    "SteakHouse", "StoreMix", "StratPlus", "StrongMax", "Studio&Salon", "StudioDental",
    "StudioStrech", "StudioÔ", "Su.Frida", "SuBiré", "SuBodega", "SuCasa", "SuFrida",
    "SuGas", "SuGaso", "SuPlaza", "SuSuper", "SuTUdeG", "SubBufalo", "SubEstacion",
    "SubEstación", "SubFC", "SubSea7", "SubliCristal", "Suc.Tepozanes", "SucMexico",
    "SuiSo", "SumandoBidas", "SunChemical", "SunL", "SuperAE", "SuperBara", "SuperC",
    "SuperCentro", "SuperConfort", "SuperFarmacia", "SuperFlex", "SuperFresh", "SuperGym",
    "SuperKompras", "SuperLeo", "SuperMAX", "SuperMas", "SuperMonkey", "SuperPapelerias",
    "SuperPizza", "SuperQ", "SuperQuo", "SuperRED", "SuperRed", "SuperYa", "SuperYa!",
    "SuplementosOax", "Sur.Sureste", "SurTienda", "SurtiTienda", "SushiMx", "SushiRoll",
    "SushiSeven", "SushiTeca", "SustentabiliCity", "SusyOpole", "SutseN", "SwimFit",
    "SwimmerskidsMexico", "SwissJust", "SyC", "SyD", "SyL", "SzVeterinaria",
    "SúperFarmacia", "SúperISSSTE", "SúperQ", "TCedis", "TDental", "TECMilenio", "TEcate",
    "TMFlex", "TMnails", "TNbuilding", "TOKAlaescalada", "TOMDAE's", "TOROMedia", "TPCell",
    "TQMéxico", "TRNetwork", "TRONiK", "TRONik", "TSTech", "TVCable", "TVeo", "TVred",
    "Ta.Co.", "Ta.Co.T.", "TaBarato", "TaCorazado", "TaCorazón", "TaKONmadre", "TaKoWings",
    "TaTa", "TabaGas", "TacMex", "TacoMania", "TacoRiendo", "TaiPak",
    "TakaBron", "TakeSabroso", "TallerMAPFRE", "TamizMas", "TaosKids", "TapNew",
    "TapiClean", "TaraHumara", "TatooStudio", "TattoShop", "TdeR", "TeMM", "TeaShop",
    "TeamWorks", "TecDepot", "TecPC", "TechComm", "TechOps", "TechSoft", "TechnoHotel",
    "TecnaPol", "TecniCARS", "TecniCentro", "TecniPiano", "TecniSpice", "TecnoCel",
    "TecnoColor", "TecnoCor", "TecnoEmpaques", "TecnoGolf", "TecnoLab", "TecnoModa",
    "TecnoMotors", "TecnoMundo", "TecnoPista", "TecnoRampa", "TecnoSuiza", "TecnóPoli",
    "TeenEx", "TeenSmile", "Tel3D", "TeleCable", "TeleGenio", "TeleSecundaria", "TeleVer",
    "TenissMania", "TensoTequio", "TepozXventour", "TeresaUriel", "TesVG", "TestEquity",
    "TestSolutions", "ThaiWok", "TheBeerBox", "TheRoof", "TheraTrain", "ThetaHealing",
    "ThorZone", "ThyssenKrupp", "TiendaPAQ", "TierrAdentro", "TimberSight", "TinCAD",
    "TintaMax", "TintaXpress", "TintoClean", "TintoWasher", "TipTop", "TlanePark", "ToGo",
    "ToV", "Todito.Fiesta", "TodoBordado", "TodoTel", "TolGas", "TomMix", "TomaseÑo",
    "TomyCars", "TonyLu", "TopDay", "TopLed", "TopNotch", "TopSmile", "TorniCenter",
    "TorreBlanca", "TortiJoya", "TostiCentro", "TotalCar", "TotalEnergies",
    "TotexQ", "TouringCoach", "TrackLocator", "TractoDiesel", "TractoZone", "TrainingMed",
    "TraktoLamp", "TraktorLab", "TranK", "TransBus", "TransCanada", "TransCreto",
    "TransIM", "TransNav", "TransportaMED", "TravelMID", "TravelMx", "TreS'C",
    "TresMarias", "TriciTaxis", "TriplayMarket", "TroppoBouna", "TruckwayMx", "Tsolk´In",
    "TuDOC", "TuDi", "TuMoto", "TuPiel", "TuSushi", "TuTruckmx", "TuYo", "TultiPark",
    "TuneUp", "TurboWash", "TusPantuflas", "Tuyo.Cafe", "TuzoBus:", "TuzoPlaza",
    "TuzooFari", "TvPromo", "TyA", "TyM", "UAEMex", "UAEMéx", "UAGro", "UATx", "UDental",
    "UDerma", "UEMSTAyCM", "UFit", "UKoro", "UMFis", "UNe", "UPChi", "UPPue", "UPTx",
    "UTPue", "UTi", "UVXpress", "UaGro", "UdEO", "UdG", "UdeC", "UdeD", "UdeG", "UdeO",
    "UlivetoTrattoria", "UltraMar", "UltraPaint", "UltraPrint", "UltrasonidoDr.", "UnADM",
    "UniCrea", "UniPuebla", "UniVO", "UnidadEstudios", "UniqueRods", "UniverMilenium",
    "UniversalAET", "UnoGas", "UpTown", "UrHouse", "UrbanCenter", "UroRenal", "V.Lawyers",
    "V.y.L.", "VAGTech", "VBalatas", "VCarranza", "VEROyED", "VIP's", "VIPets", "VIPits",
    "VIcaria", "VIllareal", "VPalomas", "VVitrocentral", "VWs", "VaRu", "VacuRoller",
    "VainillaChocolate", "ValeDent", "ValentinGomez", "VallaZoo", "VallartaSol",
    "ValorGas", "Val’Quirico", "VanRob", "VandaloSK8", "VapeLab", "VaporRey", "VasTher",
    "VeGuerrero", "VeStylo", "VeTV", "VelMont", "VelTos", "Vela.Nova", "VelaGas",
    "VendeTuAuto", "VendeTuAuto.com", "VerLogistics", "VeraHouse", "VeraPlant",
    "VeracruSano", "VerifiCentro", "VersaFlex", "VertiGO!", "VetBet", "VetE.R.",
    "VetLesant", "VetMe", "VetPet", "VetSalud", "VetSite", "VeyDe", "ViAmigo",
    "ViMe&D'AnGo", "ViaLegal", "VicBen", "VideoRola", "VidkaDent", "VidrieríaNeo",
    "VikingWings", "VilaQua", "VillaGeo", "VillaPalmira", "VillaPiel", "VillaSana",
    "VillaVera", "VisionWise", "VistaHermosa", "VistaTepoz", "VitaDerma", "VitaPlus",
    "VitalPetCare", "VitalPets", "VitroDent", "VitroFibras", "VitroHogar", "VitroLab",
    "VitroMex", "VitroPanel", "VivaBox", "VivaVet", "VivanCare", "VivanLASNAs",
    "VivePrint", "VoShi", "VolarE", "VolkMex", "VorteX", "VyVSA", "WEnergy", "WRKOffices",
    "WVoit", "WashCenter", "WeCare", "WeMonitor", "WeRbikes", "WestPoint", "WestRock",
    "WiFi", "WildFork", "WildPig", "WinPot", "WireCo", "WodBox", "WooFit", "WorkTAZ",
    "WrapHouse", "WwrKeintzen", "XGstore", "XIBALBAmx", "XIcohtzinco", "XTasea", "XTiXmi",
    "XWolves", "XXXlll", "XXl", "XaNa", "XapiEst", "XocolateDF", "XpuHa", "XtinFire",
    "YJLink", "YaaN", "YauteGrill", "YeahSmile", "YesMarCes", "YoFIT", "YoU", "YoYo",
    "YouFitness", "YouLounge", "YouYi", "ZOí", "ZaHer", "ZamGüis", "ZenDental", "ZenJoy",
    "ZenithOptimedia", "ZonAcero", "ZonaFit", "ZonaVerde", "ZoneDance", "ZooChilpan",
    "ZooVet", "ZooZooCare", "ZookanPet", "[Chelas", "_Tacuba", "a.Semi", "aLA",
    "aManriquez", "adiestrAle", "altaDerma", "apArt", "arnjueZ", "av.Tulum", "bY", "baeZ",
    "batchONE", "cCelo", "cETEc", "cedro.Vahia", "cliniC", "col.Obrero",
    "d'Ady", "d'Compus", "d'Italia", "d'Lucca", "d'Marco", "dPi", "dSoft", "deBelleza",
    "deCV", "deTekantó", "deTexto", "deTrabajadores", "deWalt", "delCalvario", "delIMSS",
    "detalladoCAR", "disfraZ", "d’Art", "d’Xalapa", "eB", "eCommerce", "eDc", "eLON",
    "eLe", "eMe", "eParts", "ePrint", "eSPAZIO", "eduMac", "espeCialidades",
    "especializadoAtzin", "fisioTerapia", "geepTultitlán", "granD", "hAbÍA", "hHper",
    "hTd", "huGO", "iBiomed", "iCrea", "iDentist", "iDoc", "iHOP", "iJas", "iL", "iLSA",
    "iLab", "iMedics", "iMoto", "iNovaGlass", "iP", "iP3", "iPark", "iPhone", "iPlaya",
    "iPodDoctor", "iPods", "iPrint", "iPro", "iRepairs", "iResolve", "iSana", "iTLabs",
    "iTech", "iTortas", "iTour", "iUfU", "iWol", "iZcalli", "inDeplo", "inHome",
    "inMateriis", "isa'S", "itchyBitsi", "jJP", "kA", "kAI", "kKrima", "kiDD", "lMar",
    "lSol", "lX", "laBelleza", "laComer", "lav•Arte", "luckyGas", "mFeni", "mobileTECH",
    "mukkaMx", "m¡Mariscos", "nH", "nUM.", "oCurt", "oXXo", "ofic.N.0732", "pRo",
    "petXclusive", "profesionalesTellería", "puriHaza", "rEs", "ramos#62B", "reCrea", "sA",
    "sLa", "sTiLo", "starDance", "suBodega", "suBodega!", "suc.Barrio", "suc.El", "superQ",
    "taMale", "terraII", "tiLatina", "traDe", "valentinO", "wWorks", "xxI",
    "~Oswaldo", "¨Cata¨", "¨Ponciano", "«Juan", "´Rubén", "´´José", "´´Subsecretaria",
    "☆Marina", "中華料理:Shang", "灿鸟（Suntory）Del", "﻿American",
]
# Se arman en un solo patrón (van más de cincuenta): una pasada en vez de una
# por marca, que con miles de places sí se nota.
_RE_KEEP = None
# Palabras indiferentes: se quedan como vengan escritas y no se proponen ni se
# marcan. "KM 110+100" se queda en KM y "Km 22" se queda en Km; igual con las
# siglas que también son palabras normales, para que "GAMA Muebles" y "Gama
# Muebles" convivan sin que ninguna de las dos salga en la lista. Solo aplica
# si la palabra ya traía alguna mayúscula: en un nombre todo en minúsculas sí
# se le pone la inicial, como a cualquier otra palabra.
RESPETAR_FORMA = {"km", "kms",
                  "dar", "gama", "idea", "mas", "med", "dic", "cat", "cab",
                  "pisa", "spa", "usa", "ok", "ar", "ap", "ta", "os", "capa",
                  # sexta tanda: las que no se pueden decidir a ciegas se dejan
                  # como vengan escritas, que es lo único que no puede hacer daño
                  "abar", "abasa", "abba", "absa", "abtec", "adex", "adia", "adni", "adwa",
                  "aecom", "aegbn", "aeme", "agape", "aglo", "aiasa", "aigsa", "aima",
                  "alco", "alda", "alera", "algol", "alsa", "alsea", "alva", "amah", "ambia",
                  "amex", "amif", "amnsa", "ance", "anmon", "apec", "apen", "apisa", "apsa",
                  "apsi", "aquor", "arcyt", "ardan", "arpac", "arris", "asap", "asea",
                  "asev", "asis", "askco", "aspe", "asuni", "atesa", "atmx", "atos", "auros",
                  "axxa", "ayvi", "balam", "bemis", "bemol", "besta", "beto", "beysa",
                  "binet", "birsa", "bread", "bydsa", "bymsa", "cacep", "cadi", "cafam",
                  "camm", "cams", "carso", "cart", "casam", "cast", "cato", "cayam", "cbmas",
                  "cbre", "ccai", "cdem", "cdni", "cdpi", "ceae", "cebi", "cebsa", "cecac",
                  "cecat", "cece", "cecit", "cecyt", "ceda", "cedei", "cedet", "cedi",
                  "cedim", "ceduk", "cefi", "cegbi", "ceio", "cejn", "cemac", "cemer",
                  "cemix", "cenka", "ceox", "cepai", "cepar", "cepog", "cerya", "cesi",
                  "ceti", "ceva", "cfea", "cicam", "cidem", "cimat", "cimav", "cims", "cisa",
                  "cisem", "cites", "citi", "citsa", "cmuch", "cnop", "coka", "comex",
                  "comsa", "cone", "conv", "cope", "coreb", "corp", "cova", "crisa", "crown",
                  "cucep", "cucsa", "curam", "cvac", "cysa", "d.j.i.s.c.", "daare", "dacsa",
                  "dags", "dakar", "damf", "daos", "dareh", "davsa", "defg", "delf", "demac",
                  "demsa", "derly", "dicsa", "digar", "dilsa", "dims", "dinsa", "dipsa",
                  "dissa", "ditmo", "dmmi", "doiaz", "dose", "drie", "dttec", "durc", "dyca",
                  "e.e.u.u.", "ebex", "ecsa", "edssa", "educa", "egade", "egap", "egat",
                  "ehisa", "ehko", "einsa", "elsei", "emaet", "emcar", "emec", "emis",
                  "emsa", "emsad", "enco", "enoc", "epsa", "eqcos", "erick", "erma", "ersa",
                  "esab", "esdm", "esmi", "estoa", "evimi", "exan", "exca", "exxa",
                  "f.n.s.i.", "fagsa", "fave", "fecsa", "fesa", "fics", "fims", "fisc",
                  "focim", "foods", "fóvea", "gafer", "gafi", "galo", "gami", "gamo",
                  "garyr", "gati", "gave", "gebi", "geea", "gein", "gema", "gepsa", "getsa",
                  "gill", "gmso", "gocar", "gopar", "goru", "guvi", "hcco", "hega", "helc",
                  "hemaq", "hisa", "hoga", "hsac", "hvac", "iafcj", "iasa", "iasd", "icam",
                  "icami", "icasa", "icce", "icem", "icnsa", "icon", "icsp", "icum", "idear",
                  "ideen", "ideka", "idtec", "idunn", "iece", "ieee", "iemsa", "iewc",
                  "ifix", "igsa", "igui", "ihsa", "iicc", "iims", "ilpea", "ilsp", "imaz",
                  "imeba", "immar", "impeg", "imsa", "inasa", "inba", "inbi", "inde", "indi",
                  "inec", "ingea", "inics", "inko", "insum", "ipasa", "ipco.", "ipem",
                  "ipesa", "ipmco", "ipnl", "ippm", "ipsa", "irpac", "isac", "isga", "isgo",
                  "itesa", "iutt", "iwtp", "jagr", "jema", "jireh", "jokr", "jomar", "jumex",
                  "kalen", "kapse", "keigi", "koat", "labnl", "lear", "loes", "lovi", "ltda",
                  "lumaa", "luva", "maba", "mach", "magg", "maggi", "mahle", "maky", "malro",
                  "mapsa", "maqro", "mdic", "meic", "mesil", "metsa", "mevsa", "mexi",
                  "meyva", "mibel", "mibos", "migs", "mimah", "minar", "mitc", "mold",
                  "molo", "mtya", "mutt", "muvi", "mysa", "nabhi", "nadro", "namm", "naza",
                  "nican", "nice", "nidec", "nitto", "nosa", "nossa", "novem", "novus",
                  "numen", "odina", "ompi", "onix", "ontal", "ortho", "osyma", "otif",
                  "oton", "parc", "pcel", "pcell", "peisa", "pepsa", "picsa", "pidev",
                  "pits", "pitt", "popo", "prome", "psaip", "ptyem", "putz", "rade", "radec",
                  "raga", "rapsa", "rasa", "rase", "rego", "relsa", "remai", "remsa", "resa",
                  "reset", "rgis", "ribs", "riisa", "rirsa", "rosco", "ryasa", "saar",
                  "sacmi", "safi", "saisa", "sapa", "sarm", "saro", "sbpro", "scuda", "sdum",
                  "sems", "sepsa", "serco", "sero", "sersa", "siam", "sier", "sigma",
                  "simaq", "simec", "sims", "sinaí", "sindu", "sios", "sisca", "sitnl",
                  "sito", "sitsa", "sitv", "siww", "sofom", "soho", "solis", "somal",
                  "stihl", "supsa", "susi", "sysco", "tdah", "teco", "tedi", "tepso",
                  "tersa", "timsa", "totsa", "trasa", "tress", "tsim", "tuesa", "tyasa",
                  "tymsa", "uabcs", "uanle", "ubim", "udat", "umeb", "umega", "upes",
                  "urrea", "usem", "ussa", "utec", "utres", "uvne", "vaeo", "veca", "vima",
                  "vipa", "vipet", "vw&man", "waxx", "weir", "woory", "xcien", "xkin",
                  "xxvi", "yosi", "zeiss", "zenda", "zuri",
                  # séptima tanda: palabras que son marca y palabra normal a la vez,
                  # se quedan como vengan escritas
                  "alfa", "arca", "arco", "care", "gas", "gym", "kia", "lala", "six",
                  "vips", "walmart",
                  # las marcas en mayúsculas: se respeta lo que escribió el editor,
                  # ni se aplastan ni se fuerzan
                  "axa", "cemex", "famsa", "femsa", "ixe", "pemex", "suspe",
                  # octava tanda: marca y palabra a la vez, o siglas que también
                  # se escriben como nombre propio
                  "aptiv", "aura", "blink", "cut", "eni", "esfer", "uach",
                  # novena tanda: ni claramente sigla ni claramente palabra
                  "@work", "agora", "agro", "akron", "alamo", "alden", "allo", "ancla",
                  "atmos", "avis", "boss", "bull", "cala", "cami", "ceci", "cedo", "cell",
                  "cepa", "ceta", "chopo", "chubb", "cias", "cnte", "cocos", "cota",
                  "dali", "damn", "deco", "dela", "dico", "doña", "dual", "eaton", "elia",
                  "emcee", "esti", "fair", "fiat", "fira", "flex", "fuel",
                  "garza", "graf", "imac", "imax", "infra", "istmo", "jade", "jong",
                  "katy", "lane", "lauro", "leoni", "lora", "lucia", "lucio", "maki",
                  "marla", "mejia", "meza", "midas", "mila", "monge", "movi", "musa",
                  "napa", "nelly", "niño", "novo", "ojeda", "orbis", "padel", "paola",
                  "patty", "pavon", "petco", "poly", "puma", "ramon", "rams", "rape",
                  "raúl", "rece", "reyno", "riga", "rios", "romo", "rosso", "ruben",
                  "ruby", "ríos", "sandi", "serna", "sete", "shea", "sica",
                  "sisa", "sorbo", "susy", "tacna", "tech", "tello", "town", "ulloa",
                  "vado", "wong", "xxii", "“meño”",
                  # décima tanda: se escriben de las dos formas en el mapa, así que
                  # se respeta lo que puso el editor
                  "+kota", "_healt", "abby", "abu", "acc", "accel", "aces", "acido",
                  "acme", "ada", "adama", "adara", "ade", "adv", "aexa", "afa", "afe",
                  "agh", "agp", "agra", "aia", "ajax", "ajb", "aje", "aji", "akil", "alc",
                  "aleph", "alf", "alfer", "alga", "alger", "alis", "alm", "almar", "alo",
                  "alpla", "altea", "altus", "amad", "amat", "amb", "ameca", "amena",
                  "amesa", "amia", "amir", "amis", "amm", "ammar", "ampm", "amway", "amy",
                  "andi", "anr", "ant", "anta", "aol", "apc", "apex", "appa", "apr",
                  "aram", "aran", "arba", "arcas", "arch", "ares", "ark", "arp", "arpa",
                  "ars", "artem", "artis", "artz", "ase", "ases", "asics", "asp", "aspa",
                  "astra", "asu", "ata", "atl", "atp", "atv", "auris", "ava", "avec",
                  "aviv", "aviva", "avro", "avt", "axe", "ayu", "babel", "bafar", "bagre",
                  "bajaj", "bajio", "bajío", "bama", "bas", "baños", "bbm", "been", "bei",
                  "bem", "berel", "bety", "bia", "bife", "bis", "blau", "bleu", "bng",
                  "bni", "bnp", "bob", "bobba", "bolis", "bom", "bor", "bos", "bot", "bsf",
                  "bufa", "buhos", "cadiz", "caem", "caf", "caffé", "cale", "calli",
                  "calza", "came", "campi", "canna", "canny", "caps", "cari", "carls",
                  "casen", "cati", "cau", "cbd", "cca", "ccd", "cch", "cctv", "cdn", "cds",
                  "ceca", "cee", "cegar", "cenit", "cep", "ces", "cfc", "chalé", "cheng",
                  "chepe", "chila", "chong", "chv", "cime", "cin", "cisco", "cite", "ciu",
                  "civac", "clap", "cni", "coapa", "cobay", "coda", "cody", "coffe",
                  "colds", "comte", "confe", "conny", "coop", "cop", "cores", "cos", "cot",
                  "cotas", "cou", "coyol", "cpr", "crac", "cre", "creci", "crei", "crepa",
                  "cres", "crs", "crt", "cta", "ctl", "cua", "cube", "cue", "cui", "cups",
                  "cuqui", "cuts", "cádiz", "dab", "daca", "dao", "dara", "daria", "dash",
                  "daza", "dci", "deck", "dei", "delco", "deo", "dep", "devin", "dgo",
                  "dich", "dicom", "diehl", "diem", "dim", "dima", "ding", "dip", "disc",
                  "dista", "dit", "diva", "divas", "dive", "dix", "dns", "dogo", "dogos",
                  "dol", "dom", "doma", "domus", "dpa", "dps", "drago", "drug", "dsp",
                  "dts", "due", "duff", "duk", "duma", "duna", "dypaq", "ear", "eb&a",
                  "ebano", "eca", "eca:", "ecce", "ect", "eda", "edayo", "edi", "edm",
                  "efe", "efi", "ego’s", "ehm", "eia", "ejem", "emt", "ene", "engel",
                  "ent", "eon", "epm", "epo", "epson", "erp", "esmad", "esme", "espn",
                  "essa", "eta", "etb", "etla", "etna", "eto", "ett", "exime", "exit",
                  "expat", "fad", "fai", "fame", "fao", "fap", "farma", "faz", "fcc",
                  "fdi", "fds", "fee", "feed", "fef", "fel", "fen", "feo", "ferre", "fes",
                  "fia", "fide", "fig", "filos", "fisio", "fixer", "flaca", "fogon",
                  "fonte", "foo", "fpv", "franz", "fsc", "ftc", "fua", "fuji", "férre",
                  "gabor", "gal", "gale", "gamas", "gamez", "gara", "gare", "garis",
                  "gasa", "gba", "gea", "gee", "geeks", "gemma", "gens", "gepp", "gersa",
                  "gim", "gin", "gluck", "gmt", "gnu", "goal", "goat", "god", "gonza",
                  "gora", "gou", "gpo", "gramo", "gre", "grs", "gruas", "grúas", "gta",
                  "guna", "gut", "gyg", "gámez", "güera", "hades", "haf", "haus", "havoc",
                  "hec", "heidi", "helix", "hem", "heme", "her", "heros", "hess", "hicks",
                  "hidra", "higa", "hino", "hive", "holtz", "homun", "homún", "hood",
                  "hood’s", "hop", "horeb", "hour", "hpa", "hules", "huo", "ibn", "ica",
                  "icee", "ich", "icp", "ics", "ida", "idem", "idi", "ids", "ifa", "iia",
                  "iku", "ilp", "ils", "ilse", "ilya", "ime", "img", "imp", "indy", "inge",
                  "inova", "inox", "insul", "inta", "ipsos", "ira", "irl", "isco", "isseg",
                  "ita", "its", "itto", "itza", "ius", "ives", "ixil", "jabil", "jaca",
                  "jai", "jama", "jamay", "jang", "japay", "jaque", "jaquè", "jaral",
                  "jauja", "jaus", "jebla", "jed", "jem", "jes", "jmj", "jobs", "joh",
                  "jolie", "jony", "jor", "jovi", "juma", "jumbo", "kabah", "kafka",
                  "kaori", "kara", "karam", "kas", "kasa", "kavak", "keen", "kekas",
                  "kikos", "kit", "klin", "kom", "kota", "ksa", "kumon", "kun", "lac",
                  "lad", "lae", "lamar", "lao", "lap", "lar", "larva", "latam", "latte",
                  "lau", "law", "lax", "laz", "lei", "leroy", "leva", "levin", "liam",
                  "lib", "lidia", "lien", "ligia", "limbo", "lina", "lis", "lit", "lla",
                  "loba", "log", "logos", "lom", "lowe", "ltd", "lte", "luc", "lucid",
                  "lui", "luma", "lumar", "lupus", "luxe", "lxs", "lyon", "mabe", "maca",
                  "magda", "magma", "magra", "magro", "mah", "mai", "maipo", "maja",
                  "majo's", "malia", "malú", "mamba", "mao", "map", "mary's", "matco",
                  "mati", "mayab", "mayte", "maz", "mc'p", "mca", "mcc", "mel", "mela",
                  "memo's", "memos", "mer", "merza", "meson", "mess", "meti", "metz",
                  "mezon", "mib", "mic", "michi", "mies", "mifel", "mig", "migue", "mika",
                  "mim", "min", "mince", "mino", "misc", "miu", "mixes", "mlb", "moa",
                  "moba", "mobo", "moca", "monas", "moshé", "most", "mot", "mote's",
                  "moyo", "mpp", "mrs", "msn", "mta", "mud", "mui", "murad", "nadia",
                  "nail", "nal", "nazas", "nba", "ndc", "nec", "nei", "nery", "nes", "ngc",
                  "nhk", "nia", "nic", "nicte", "nidos", "niki", "nikté", "nisha", "nissi",
                  "noa", "noam", "nodo", "noma", "nor", "norm", "nov", "npc", "numa",
                  "nyt", "oak", "ocr", "odas", "odell", "ofe", "ofix", "ohana", "ohl",
                  "ohm", "okey", "oki", "olab", "oli", "omc", "omi", "ona", "ono", "orca",
                  "orco", "orfeo", "ori", "orsan", "ose", "osel", "oslo", "oster", "ote",
                  "owl", "oyo", "paal", "pae", "paje:", "paleo", "palmo", "pami", "pani",
                  "pap", "pate", "pavón", "paws", "pbs", "pca", "pcr", "pda", "pdte",
                  "pdv", "peana", "peek", "pepes", "pes", "pet´s", "peñón", "pff", "pga",
                  "phi", "pichi", "pid", "pijo", "pir", "plast", "plc", "plot", "pnc",
                  "poi", "poke", "polab", "pos", "posh", "poyo", "po’yo", "pp's", "ppd",
                  "privé", "proa", "prom", "pros", "psd", "psp", "psv", "pta", "pts",
                  "pujol", "pull", "puri", "pym", "pza", "qro", "quad", "racks", "raf",
                  "rami", "rap", "rcd", "reb", "rec", "reca", "redu", "ref", "rega",
                  "regil", "reiki", "remar", "ren", "repo", "revo", "rgb", "riko", "rime",
                  "rines", "rip", "rise", "riu", "rom", "rome", "romy", "roof", "roper",
                  "rosi", "rosy", "rotor", "roxy", "rpg", "rpp", "rta", "rua", "rub",
                  "rudi", "rut", "ryr", "saam", "sab", "sable", "sado", "said", "sam's",
                  "sao", "sap", "sari", "sato", "saver", "sax", "sayab", "sayer",
                  "sazon", "scan", "scifi", "sdp", "secc", "sel", "sema", "sens", "sente",
                  "servi", "sgc", "shelo", "shin", "sick", "sid", "siem", "sii", "sika",
                  "silao", "sip", "sir", "sis", "sisal", "sisi", "sitúa", "siu", "slabs",
                  "snaks", "snap", "snk", "soma", "sona", "soni", "sons", "sopes", "sou",
                  "spy", "src", "srl", "srt", "ssd", "sse", "ssh", "sss", "sto", "sui",
                  "sum", "sup", "supra", "surte", "swat", "syd", "tabi", "taboo", "tags",
                  "tajo", "tako", "tama", "tame", "tamex", "tana", "tape", "tarro", "tas",
                  "tate", "tato", "tatto", "tavo", "tb&c", "tca", "tda", "teca", "tem",
                  "tepa", "terna", "terre", "tetiz", "teto", "teté", "than", "thc", "thor",
                  "tiara", "ticul", "tios", "tip", "tkm", "tmb", "tna", "tocho", "togo",
                  "toks", "tomy", "toon!s", "topa", "tory", "tot", "toyo", "toña", "tri",
                  "trish🌟", "try", "tsu", "tte", "tuc", "tui", "tuy", "tvs", "two", "tyc",
                  "tyres", "uagro", "uai", "uci", "uco", "udg", "udo", "ufc", "umaps",
                  "unc", "une", "uned", "unis", "unit", "unta", "upa", "upc", "upv",
                  "urbe", "usac", "usb", "use", "usm", "ust", "uti", "uvi", "uxmal",
                  "valeo", "vali", "vda", "vds", "vemo", "vesta", "vih", "vil", "vito",
                  "vulka+", "wave", "wee", "wen", "wide", "wise", "wpp", "wraps", "wsp",
                  "wurth", "xalpa", "xel", "xola", "xoxo", "xxx", "xxxiv", "xxxv", "yaki",
                  "yana", "yann", "year", "yeya", "yola", "yolis", "yolo", "yonke", "yuan",
                  "yupi", "zac", "zama", "zamá", "zayas", "zazil", "zenit", "zia", "ziba",
                  "¨lolo¨", "órale"}

# Palabras que Santiago revisó y descartó: la corrección está bien y no son
# siglas. No cambian nada de la ortografía, solo sirven para que la página de
# revisión no las vuelva a preguntar, en cualquier navegador.
NO_SON_SIGLAS = {
    # siglas revisadas 2026-11-19
    "McDonalds", "JUMP", "kICKBOXING", "LARGA", "ROLL", "BOWL", "RECTA", "CALLE", "CARGA.",
    "MORCA", "MADIN", "JOIA", "GIAN", "EBTUN", "FED.", "ROO.", "ANEA", "CLj.",
    "AIR", "ALO!", "AROVA", "ARSA", "ARTEAGA", "BANCO", "BANORTE",
    "CAUSA", "CESAME", "CHAPA", "COCACOLA", "COPY", "CREE", "Chilorio'S",
    "CoSinaloa", "DANSA", "DE", "DELTAPLAST", "DEM", "DENTAL", "DIMAC", "DK", "EJIDO", "EL",
    "EPCA", "EXA", "FE", "FED", "FERSA", "FESTO", "Fisher'S", "GALES", "GIS", "GISA",
    "GNZLZ", "GOMA", "GOVI", "GRILL", "GST", "GVE", "GÜERO", "IN", "INBURSA",
    "INNOTEC", "IPOC", "IRSA", "ISUZU", "JAPASA", "JDF", "JESUS", "JIBE", "JIS", "JOSE",
    "JUANA", "KID'S", "KMIN", "LAGUNA", "LALO", "LAMSA", "LUMEN", "LYRBA",
    "MADRE", "MAPFRE", "MAQCER", "MAVITHA", "MAY", "MEDICAB", "MEZE", "MILSA",
    "MINSA", "MUMA", "MUR", "NAN", "NET", "NGFIT", "NORCAST", "ORAL", "OSC", "OSEA",
    "PArque", "PLANO", "PLIMSA", "POWER", "PRAISA", "PUNTO", "PaPa", "REMI",
    "RENTA", "REPSA", "RIVA", "SACSA", "SALIN", "SEKKAN", "SHORE", "SIMAS", "SIMSA", "SOSA", "SUPERIOR", "SURA", "SURMAN", "TOJI", "TOKA", "TYCSA", "URBAN", "VARA",
    "VELEZ", "VERSA", "VIMSA", "VOSS", "WALK", "XFIT", "iGUi",
    # sexta tanda: palabras y nombres escritos a gritos, la corrección es la buena
    "11:ONCE", "ABEL", "ALTA", "AMA", "AMOR", "APOYO", "AQUI", "AREA", "ARENA", "AS", "ASI",
    "CANTÚ", "CASA", "CASTA", "CLARA", "CLUB", "COLOR", "CORTE", "CRUZ", "DATA", "DEEP",
    "DENSO", "DES", "DIAZ", "DIEGO", "DIEZ", "DIGA", "DON", "EH", "ELITE", "ESA", "ESE",
    "ESTE", "ETAPA", "FIFA", "FLOR", "GALA", "GAME", "GAMMA", "GORDO", "GROUP", "GRUPO",
    "HALO", "HOME", "HOPE", "INDIO", "IRENE", "IZZI", "JENNY", "JUAN", "LEAL", "LEGO",
    "LEONA", "LIFE", "LINDA", "LOVE", "LUNA", "MAN", "MARIA", "MARS", "MART", "MAX", "MI",
    "NO.", "NUEVA", "ON", "PASA", "PEGAR", "PEPE", "POLLO", "POP", "PROF", "PUNTA", "REDES",
    "ROBLE", "SALÓN", "SAME", "SAN", "SANTA", "SANTO", "SER", "SIGUE", "SOGA", "SUSHI",
    "TACOS", "TAURO", "TE", "TEAM", "THINK", "UNICA", "UNO", "VA", "VISTA", "VIVES", "VIVIR",
    "WASH",
    # octava tanda: palabras normales escritas a gritos
    "CAMPO", "NIÑOS", "RIO", "SALUD", "SHOP",
    # novena tanda: palabras y nombres de pila a gritos, y dedazos del tipo
    # "EStacionamiento"
    "AGUA", "AGimnasia", "ALMAS", "ALTO", "ALumnos", "AMAR", "ANDY", "ANGLO", "AULAS",
    "AVES", "AVILA", "BAJA", "BALLS", "BAR", "BARCO", "BELLA", "BEST", "BETTY", "BLUE",
    "BOOM", "BOOTS", "BUEN", "CAE", "CAFE", "CALI", "CANO", "CARGO", "CASE", "CLEAN",
    "COBRE", "COCA", "COCO", "COLA", "COLÓN", "CREA", "CUmbres", "DAMAS", "DEPOT", "DIOS",
    "DIOSA", "DRIVE", "EStacionamiento", "FARMS", "FELIX", "FINCA", "FIesta", "FORD",
    "FRAY", "FÉLIX", "GASES", "HIpodromo", "HORNO", "HOTEL", "INDEX", "JAIME", "JARA",
    "JESÚS", "JORGE", "JOSÉ", "JOYA", "JULIA", "JUNTA", "JUSTO", "KING", "LAGOS", "LEY",
    "LILY", "LLantera", "LOCAL", "LOLA", "LOPEZ", "LUIS", "LUZ", "LÓPEZ", "MAGNA", "MAR",
    "MARY", "MARZO", "MARÍA", "MAYOR", "MAría", "MEGA", "MILAN", "MINA", "MINI", "MITO",
    "MIscelánea", "MIsión", "MONTE", "MUNDO", "NIÑA", "NUEVO", "ORTIZ", "PARRA", "PATIO",
    "PEREZ", "PERLA", "PEÑA", "PIZZA", "PInto", "PLANT", "PLAY", "PLAZA", "PODER", "PRESA",
    "PRINT", "PRches", "PÉREZ", "RAMOS", "RAYOS", "READY", "REAL", "RED", "REINO", "REYES",
    "ROCA", "ROJA", "ROJAS", "RUIZ", "RURAL", "SALON", "SEMI", "SHELF", "SIMON", "SIN",
    "SMART", "SOL", "SOUND", "SPORT", "STEPS", "STORE", "STRIP", "SUPER", "SUR", "TERRA",
    "TIjuana", "TONY", "TOOLS", "TOROS", "TRATE", "TRES", "ULTRA", "UNICO", "UNION",
    "USOS", "VALEN", "VALLE", "VEGAS", "VIDA", "VILLA", "VIUDA", "VIVA", "WALL",
    # décima tanda: palabras normales, nombres de pila y marcas que en el mapa
    # ya se escriben con mayúscula inicial
    "\"ARIES\"", "\"ARJA\"", "\"ATHOZ\"", "\"AYG\"", "\"Andres", "\"Angel", "\"Angel\"",
    "\"Arpe\"", "\"Asociacion", "\"BARDO\"", "\"BEYLE\"", "\"BigHielo\"", "\"CAIP\"",
    "\"CASA", "\"CEIT\"", "\"CESAR\"", "\"CIRIA", "\"CITY", "\"COCU\"", "\"CUPER\"",
    "\"Cafe", "\"Cancun", "\"Cancun\"", "\"Car", "\"Cid\"", "\"Cri", "\"DANY\"",
    "\"DEMAR\"", "\"DON", "\"Dr.José", "\"EFRA\"", "\"ERY\"", "\"ESBAO\"", "\"ESME\"",
    "\"Eben", "\"Eco", "\"Educacion", "\"Estacion", "\"FAJA", "\"Finsa\"", "\"GAYA\"",
    "\"GRAL.", "\"GRUPO", "\"GUIA", "\"Garcia\"", "\"Gutierrez\"", "\"HOLA", "\"Hector",
    "\"ICA\"", "\"IL", "\"ING.", "\"Ing.", "\"Isa\"", "\"JAime", "\"JEM\"", "\"JOSE",
    "\"Ja&Vy\"", "\"Jahss\"tacos", "\"Jardin", "\"Jardin\"", "\"Jesus", "\"Jose", "\"Jr\"",
    "\"KAREN\"", "\"KO\"", "\"LEYES", "\"LEÓN\"", "\"LIRA\"", "\"LOPEZ\"", "\"LUNA\"",
    "\"LUZ", "\"LUÍS", "\"LYE\"", "\"Leon", "\"Lic.", "\"Lo", "\"Lopez", "\"Lopez\"",
    "\"MARIO", "\"MAYO\"", "\"MELY\"", "\"MI", "\"MONI\"", "\"MORA", "\"MYG", "\"Ma.",
    "\"Marco", "\"Maria", "\"Martin", "\"Martinez", "\"Martinez\"", "\"Mazatlan",
    "\"Moy\"", "\"Mr.", "\"NACE\"", "\"NEW", "\"NIÑOS", "\"Na", "\"Nezahualcoyotl\"",
    "\"Nova\"", "\"OdontoStetic\"", "\"OrtoDentalMID\"", "\"Oscar", "\"PEPE's\"",
    "\"PIZCA", "\"Panaderia\"", "\"Paraiso\"", "\"Perez\"", "\"Pp`s\"", "\"Píik'il",
    "\"Q.F.B.", "\"RAFA\"", "\"RAMBO\"", "\"REAL\"", "\"RIAL", "\"ROJAM\"", "\"ROOF",
    "\"ROTO\"", "\"Ramirez\"", "\"Raul", "\"Republica", "\"Rodriguez\"", "\"SABES\"",
    "\"SAC", "\"SAGUS\"", "\"SALUD", "\"SAN", "\"SI", "\"SID\"", "\"SOLIN", "\"SUPER",
    "\"SUTAJ\"", "\"Sanchez\".", "\"Sr.", "\"Super", "\"TABER\"", "\"TRINO",
    "\"TecnoTek\"", "\"TonaChiken\"", "\"U.A.B.J.O.\"", "\"URSS\"", "\"VASCO", "\"VERA\"",
    "\"VICKA\"", "\"VIKIS\"", "\"Victor", "\"VulcanizaMora\"", "\"X'corazon\"",
    "\"XicoTencatl\"", "\"YARO\"", "\"ZaZ\"", "\"Zoe\"", "\"fisioNaia\"", "+LUZ", "@WORK",
    "ABE", "ABRIL", "ACA", "ACERO", "ADAPT", "AEREA", "AEREO", "AERO", "AGA", "AGAVE",
    "AGS", "AGUAS", "AID", "AIRE", "AKI", "AKÁ", "ALAS", "ALBA", "ALCE", "ALE", "ALEX",
    "ALEXA", "ALI", "ALOHA", "ALPHA", "ALTER", "ALTOS", "AMADO", "AMAN", "AMARA",
    "AMATE\"", "AMIGO", "ANA", "ANDO", "ANEXA", "ANEXO", "ANGEL", "ANIMA", "ANITA",
    "ANgel", "APOLO", "AQUA", "ARABE", "ARAI\"", "ARCOS", "ARE", "ARGOS", "ARI", "ARIES",
    "ARMOR", "ARMY", "AROMA", "ARQ", "ART", "ARTE", "ARTES", "ASEO", "ASILO", "ASÍ", "ATT",
    "ATencion", "AUDI", "AUDIO", "AUGE", "AUTO", "AUTOS", "AVERY", "AVenidas", "AYALA",
    "AYUDA", "AZUL", "AÑO", "BABY", "BACA", "BACK", "BACO", "BADEN", "BADER", "BAG",
    "BAHÍA", "BAJO", "BAL", "BALI", "BANCA", "BANDA", "BANK", "BARA", "BARBA", "BARCA",
    "BARI", "BARRA", "BASE", "BAY", "BAZAR", "BE\"", "BEAR", "BEATS", "BEC", "BECA",
    "BEER", "BEERS", "BEL", "BELÉN", "BERNA", "BERRY", "BETA", "BICI", "BIG", "BIKE",
    "BIKE'S", "BIKES", "BILLY", "BIMBO", "BIO", "BIOS", "BLACK", "BLU", "BOATS", "BOBBY",
    "BOCA", "BODY", "BOGA", "BONA", "BORDO", "BORJA", "BOSCH", "BOSCO", "BOTAS", "BOWLS",
    "BOX", "BOXES", "BOYS", "BRAVA", "BRITO", "BRYAN", "BUCEO", "BUICK", "BUNCH", "BUfete",
    "CABE", "CABLE", "CABO", "CABOS", "CAES", "CAFÉ", "CAJON", "CAKE", "CALVO\"", "CAMP",
    "CAMPA", "CAN", "CANDY", "CANSA", "CANTO\"", "CAOS", "CAPAZ", "CAPI", "CARLO", "CARNE",
    "CARS", "CASES", "CAVE", "CAÑON", "CEDAR", "CEDE", "CEDRO", "CEIBA", "CEL", "CELIA",
    "CERDO", "CERO", "CERRO", "CHA", "CHAN", "CHATO", "CHAVA", "CHE", "CHEAP", "CHEF",
    "CHELA", "CHEMA", "CHEZ", "CHINA", "CHINO", "CHINO\"", "CHIVO", "CHUY", "CIA", "CIBER",
    "CIEL", "CIEN", "CINE", "CINTA", "CIO", "CISNE", "CITY", "CIVIL", "CLEO", "CLIC",
    "CLIMA", "COA", "COBOS", "COBRA", "COBRO", "COL", "COLO", "COMA", "COMUN", "CONS",
    "COR", "CORA", "CORE", "CORRO", "COSME", "COSTA", "COTO", "COnservas", "CRAFT",
    "CREAR", "CRECE", "CREER", "CREO", "CRIO", "CRIS", "CROSS", "CRUST", "CRÉME", "CRÍ",
    "CTO", "CUATE", "CUERO", "CUIDA", "CUNA", "CUP", "CURVA", "CYBER", "DABA", "DADOS",
    "DALE", "DALIA", "DALY", "DAN", "DANCE", "DANDY", "DANTE", "DANY", "DARIO", "DARÍO",
    "DAY", "DAYS", "DEAN", "DECOR", "DEERE", "DELL", "DELTA", "DENT", "DENTI\"", "DEPTO",
    "DIA", "DIANA", "DIAS", "DIAZ\"", "DICE", "DIDI", "DIE", "DIGNA", "DINA", "DINO",
    "DIO", "DISCO", "DOCE", "DOG", "DOGS", "DOLOR", "DONDE", "DONG", "DORA", "DOS", "DRA",
    "DRAFT", "DULCE", "DUO", "DURAN", "DUTCH", "DÍA", "DÍAS", "EAGLE", "EASY", "EDEN",
    "EDGAR", "EDGE", "EDITH", "EDO", "EDU", "EDÉN", "EGO", "EJE", "ELSA", "EMMA", "ENDE",
    "ENTE", "ENTRE", "ENVÍA", "ERA", "ERI\"K", "ERIK", "ERIKA", "EROS", "ESTA", "ETC",
    "EVA", "EVENT", "EXPO", "EXTRA", "FABIO", "FACIL", "FANNY", "FAR", "FARO", "FAT",
    "FAY", "FCO", "FELIZ", "FEMME", "FER", "FER\"", "FIDEL", "FIGHT", "FINOS", "FIRE",
    "FIRMA", "FIRST", "FISH", "FIVE", "FIX", "FIestas", "FLAG", "FLASH", "FLOOR", "FOCAL",
    "FONDA", "FONDO", "FOOD", "FOOLS", "FORO", "FORZA", "FOUR", "FOX", "FRAGA", "FRANK",
    "FRIDA", "FRIOS", "FROM", "FRUIT", "FRÍO", "FUEGO", "FUGA", "FULL", "FUN", "FUT",
    "FÁCIL", "FÉNIX", "GABO", "GAIA", "GALLO", "GAMES", "GANTE", "GARAY", "GATE", "GATOS",
    "GAY", "GET", "GIANT", "GIO", "GIRO", "GIgante", "GLASS", "GOL", "GOLFO", "GOMEZ",
    "GOOD", "GOOSE", "GOTA", "GOYO", "GRAL", "GRAN", "GRAND", "GREEN", "GRO", "GUAPA\"",
    "GUAY", "GUIA", "GULF", "GUS", "GÓMEZ", "GÜERA\"", "HAB", "HAIR", "HAPPY", "HARD",
    "HAY\"", "HELM", "HERA", "HERTZ", "HIGH", "HILDA", "HILL", "HILLS", "HIT", "HIdalgo",
    "HNOS", "HOGAR", "HOJA", "HONDA", "HONEY", "HORAS", "HORUS", "HOT", "HOUSE", "HUA",
    "HUB", "HUGO", "HULE", "HUT", "IBA", "IBERO", "IBIS", "ICE", "IDEAL", "IDEAS", "IMAN",
    "INES", "INK", "INNER", "INSTA", "INTER", "IRISH", "IRMA", "IRON", "ISIS", "ITO",
    "IVORY", "JACK", "JAL", "JAZZ", "JEANS", "JEFE", "JET", "JHON", "JIMMY", "JOHN",
    "JONAS", "JOVEN", "JR.\"", "JUAN\"", "JUDAS", "JUEGA", "JULIO", "JULY", "JUNTO",
    "KAHLO", "KAI", "KALA", "KALI", "KAN", "KAR", "KAREN", "KAROL", "KEN", "KENIA",
    "KENYA", "KEVIN", "KEY", "KIDS", "KIKE", "KIKO", "KIM", "KInder", "KOALA", "KONG",
    "KOOL", "KUNG", "KWAN", "KWON", "LADY", "LAGO", "LAN", "LAND", "LARA", "LASER",
    "LATEX", "LAVA", "LEE", "LEER", "LEGAL", "LENA", "LENTO", "LEO", "LEON", "LERDO",
    "LERMA", "LES", "LEX", "LEYVA", "LEYVA\"", "LEÑA", "LEÓN", "LIBRE", "LIC", "LICEO",
    "LIGA", "LILI", "LIM", "LIMA", "LIMÓN", "LINDE", "LINE", "LINEA", "LINO", "LIRA",
    "LIVE", "LIZ", "LIbertad", "LInares", "LLAMA", "LLANO", "LOCA", "LOCK", "LOCO",
    "LOGRA", "LOL", "LOMA", "LOMAS", "LONAS", "LOOK", "LOOK'S", "LORE", "LOTE", "LOTUS",
    "LOU", "LU&JO", "LUCA", "LUCCA", "LUGO", "LUIS\"", "LUISA", "LULA", "LULU", "LÁSER",
    "MAAS", "MACHO", "MACRI", "MACRO", "MAGA", "MAGIC", "MAGO", "MAGOS", "MAIA", "MAIL",
    "MAJO", "MAKE", "MALA", "MALLA", "MANDE", "MANO", "MANOR", "MANTA", "MANTO", "MANÍA",
    "MAPA", "MAR\"", "MARA", "MARC", "MARE", "MARIN", "MARK\"", "MARTE", "MARTI", "MASA",
    "MASS", "MATA", "MATE", "MATEO", "MATIC", "MATO", "MATT", "MAURI", "MAYA", "MAYO",
    "MAZA", "MAZDA", "MEAT", "MEC", "MEDIA", "MEDIO", "MEET", "MEGAN", "MEJOR", "MEMO",
    "MEN", "MEN'S", "MENA", "MERA", "MERE", "MESA", "MESAS", "MET", "METAL", "METRO",
    "MIA", "MICH", "MICRO", "MID", "MIDE", "MIER\"", "MIGAS", "MIKE", "MIKEL", "MIL",
    "MINAS", "MIND", "MIO", "MIRA", "MIRO", "MIS", "MISS", "MIX", "MIlenio", "MOBIL",
    "MODA", "MODE", "MOM", "MON", "MONDO", "MONO", "MOO", "MOON", "MORA", "MORE", "MORO",
    "MORSA", "MOTEL", "MOTO", "MOTOR", "MOTOR\"", "MOTOS", "MUDO", "MULTI", "MURO",
    "MUSAS", "MUSIC", "MUlti", "MUÑOZ", "MÁS", "MÍA", "MÍO", "MÓVIL", "NACHO", "NAIL'S",
    "NAILS", "NAM", "NANA", "NANCY", "NATA", "NAVA", "NAVE", "NAtural", "NEGRA", "NEGRO",
    "NENA", "NEON", "NERI", "NETO", "NEURO", "NEW", "NEXUS", "NEZA", "NIETO", "NIKE",
    "NINA", "NINO", "NINO\"", "NINOS", "NITRO", "NIcolás", "NOBEL\"", "NOE", "NOEL",
    "NOGAL", "NORA", "NORIA", "NORTE", "NORTH", "NOW", "NTRA", "OASIS", "OBRAS", "OCEAN",
    "OFF", "OIL", "OJO", "OLMOS", "OMAR", "OMEGA", "ONCE", "ONION", "OPEN", "ORION",
    "ORIÓN", "ORO", "ORO\"", "OSO", "OSO\"", "OSO”", "OSUNA", "OTERO", "OmegA\"", "PABLO",
    "PAC", "PACK", "PACO", "PACO\"", "PADUA", "PAI", "PAISA", "PAK", "PALMA", "PANDA",
    "PANEL", "PANZA", "PAO", "PAPA", "PAPEL", "PAPER", "PAR", "PARE", "PARIS", "PARK",
    "PART", "PARTS", "PARTY", "PASA®", "PASEO", "PASO", "PASTA", "PAT", "PATAS", "PATO",
    "PAUL", "PAUSE", "PAZ", "PArroquia", "PEAKS", "PECAS", "PEDRO", "PENAL", "PENNY",
    "PEPE\"", "PEPSI", "PEQUE", "PER", "PERRO", "PETIT", "PETRO", "PHONE", "PHOTO", "PIA",
    "PIBES\"", "PIC", "PIES", "PILA", "PILI", "PINK", "PINO", "PINOS", "PIO", "PIPO",
    "PIRU\"", "PISO", "PISOS", "PIT", "PLACE", "PLAN", "PLANS", "PLATA", "PLATA”", "PLAYA",
    "PLAYA|", "PLUS", "POINT", "POLI", "POLO", "POOL", "POOLS", "PORTA", "POZA", "POZO",
    "PRADO", "PREPA", "PRICE", "PRIME", "PRIMO", "PRISA", "PRIX", "PRO", "PROFE", "PTE",
    "PUB", "PUEDE", "PULPO", "PUMAS", "PUPPY", "PURA", "PURE", "QKS\"", "QUE", "QUESO",
    "QUICK", "RADIO", "RAFA", "RALLY", "RAMA", "RAMAS", "RAMEN", "RAMO", "RAMÓN", "RAUL",
    "RAW", "RAY", "RAYON", "RAZA", "RECO", "REINA", "RENT", "RES", "REST", "RETO", "RETRO",
    "REY", "REY\"", "REYNA", "RIA", "RICA", "RIDE®", "RIOJA", "RITA", "RIVAL", "RIVAS",
    "RIZO", "RIviera", "RO\"", "ROAD", "ROCHA", "ROCHE", "ROCK", "ROGER", "ROJO", "ROJOS",
    "RONDA", "ROO", "ROOM", "ROOMS", "ROPA", "ROQUE", "ROSA", "ROSAS", "ROSS", "ROTO",
    "ROY", "ROYAL", "RUBI", "RUBIO", "RUEDA", "RULFO", "RUTA", "RÍO", "R•E•D", "SABES",
    "SABOR", "SABOR\"\"", "SAC", "SACOS", "SADA", "SAFE", "SAGA", "SAI", "SAINT", "SAINZ",
    "SAL", "SALA", "SALEM", "SALLY", "SALTO", "SAMA", "SAN'S", "SANA", "SANO", "SARA",
    "SASHA", "SCENT", "SCOUT", "SCUBA", "SEA", "SEAL", "SEAN", "SEAS", "SECA", "SECO",
    "SEDA", "SELLO", "SENDA", "SERIE", "SERV", "SEX", "SEXTO", "SEXY", "SHACK", "SHARP",
    "SHINE", "SHIRT", "SHOES", "SHOW", "SHURE\"", "SIGA", "SIGLO", "SIL", "SILES",
    "SILO\"", "SILVA", "SIMI", "SINAI", "SION", "SITIO", "SIglo", "SItio", "SKATE",
    "SKINS", "SMILE", "SNACK", "SOLA", "SOLAR", "SOLE", "SON", "SONY", "SOTO", "SOY",
    "SPEED", "SPOT", "SRA", "STA", "STAGE", "STAMP", "STAR", "STARS", "STATE", "STEEL",
    "STEP", "STONE", "STOP", "STYLE", "STudio", "SUBE", "SUC", "SUIZA\"", "SUIZO", "SUMA",
    "SUMO", "SUN", "SUNNY", "SUS", "SUllivan", "TAB", "TAC", "TACO", "TACO'S", "TADEO",
    "TALA", "TAM", "TANGO", "TAPAS", "TATA", "TAXI", "TAXIS", "TAZA", "TEA+", "TECHO",
    "TECNO", "TELAS", "TEO", "TEPIC", "TERE", "TESLA", "TEST", "TEX", "TEXAS", "TElcel",
    "THAI", "TIA", "TIGER", "TIGRE", "TIKI", "TIM", "TIME", "TINA", "TIO", "TIRE", "TIRES",
    "TIRO", "TITA", "TITO", "TOCA", "TODO", "TOKYO", "TOMA”", "TOMO", "TOOL", "TOOLS\"",
    "TOPIC", "TOR", "TORNO", "TORO", "TORRE", "TOTAL", "TOTEM", "TOTO", "TOURS", "TOWER",
    "TOYS", "TOÑO", "TRAJE", "TRAMO", "TRANS", "TREN", "TRINI", "TROOP", "TRUCK", "TULA",
    "TULUM", "TURBA", "TURBO", "TURCO", "TURIN", "TWIN", "UBER", "ULA", "UNI", "UNIDA",
    "UNIÓN", "UPPER", "URB", "USO", "USadas", "UÑAS", "VACA", "VAGA", "VAL", "VALE",
    "VALUE", "VAN", "VAS", "VAlue", "VEGA", "VEL", "VELA", "VENDO", "VENTA", "VENTA\"",
    "VENTO", "VER", "VERA", "VERDE", "VIAJE", "VIAS", "VIC", "VICKY", "VIDAL", "VIEJA\"",
    "VIEJO", "VIENA", "VIEW", "VIGA", "VIN", "VINOS", "VIO", "VIP'S", "VITA", "VITAL",
    "VITRO", "VIVE", "VIVO", "VIctoría", "VIvienda", "VOGUE", "VOLVO", "VON", "VOY",
    "VUELO", "ViIlla\"", "WAL", "WEAR", "WEB", "WEBER", "WERIS\"", "WEST", "WET", "WHALE",
    "WING'S", "WINGS", "WOMAN", "WOMEN", "WON", "WORK", "WORLD", "WOW", "XICO", "YAK",
    "YOGA", "YORK", "ZAR", "ZARA", "ZEN", "ZEUS", "ZONA", "ZONE", "ZORRO",
    "artesanías\"La", "¡QUE", "ÁRABE", "ÁREA", "ÉLITE", "ÚNICA", "“CASA", "“CASA”",
    "“CIEBI”", "“CLUB", "“Cesar", "“Clinica", "“DON", "“FORO”", "“GHueve”", "“HILOS",
    "“HielON”", "“ISIS”", "“Jardin", "“KOS”", "“LEO”", "“Lic.", "“MEÑO”", "“MI", "“Mexico",
    "“NIETO”", "“PRONI”", "“ROCA”", "“ROTO”", "“SALON", "“SIDAD”", "“Unid”", "“VITSA",
    "”LaCovacha\"",
    # décima tanda (cola): lo que el diccionario sí corrige a propósito
    # (Citibanamex, FedEx, Sam's Club) y las palabras de dos letras
    "\"Dr.", "\"Dra.", "\"Ledi\"", "\"Loar", "\"Pelu2\"", "\"Prof.", "\"Sta.", "#FNP",
    "19ºN", "20°N", "52’S", "5•C", "87°W", "A&A", "A&B", "A&C", "A&G", "A&M", "A&R", "A+A",
    "A+B", "A+D", "AHLĀ", "AJUA!", "At&T", "B+B", "BY:EL", "C&SI", "C.P:", "CDMx",
    "CitiBanamex", "ClInica", "DOMVZ&", "DUCK`S", "D´FOX", "D´PAUL", "E&A", "E+A", "EGO’S",
    "EcoVia", "FEDEX", "FedEX", "F|O", "H+K", "HERGO;", "HOOD’S", "JE&KA", "K+A", "K+S",
    "K´IWIK", "L+B", "MAJO'S", "MARY'S", "MC'P", "MEMO'S", "MOTE'S", "MegaCable", "NO",
    "P&NINE", "PAJE:", "PET´S", "PP'S", "R.'.L.'.S.'.", "SAM'S", "SAMS", "SEARS", "SI",
    "SPL*", "SU", "ScotiaBank", "SubWay", "Suc.Tuxtla", "T+H", "TACO’N", "TOON!S",
    "TOTO’S", "TRISH🌟", "TU", "TaQueria", "TotalPlay", "T•S•R", "VA&ZA", "VULKA+",
    "VW&MAN", "VeraCruz", "YA", "YU’VA", "_HEALT", "citiBanamex", "tijuAna", "¨LOLO¨",
    "´´SUCK´´",
}

# ---------------------------------------------------------------------------
# Revisión de abreviaturas del 23-nov-2026 (pedida por Santiago)
# ---------------------------------------------------------------------------
# ALLOWED es la lista de siglas que se escriben en mayúsculas. Con el tiempo se
# le colaron abreviaturas y palabras comunes, y por eso el panel proponía
# "DR. Pérez", "CAR Wash", "Carl's JR", "ALL Inclusive" o "Estacionamiento
# AXTEL". Todo lo de abajo sale de ALLOWED y entra a NO_SON_SIGLAS (para que no
# se marque como "sigla aplastada" cuando venía en un nombre escrito a gritos).

# Tratamientos y abreviaturas: siempre con mayúscula inicial, y conservan el
# punto si lo traían ("LIC. Benito Juárez" -> "Lic. Benito Juárez").
ABREVIATURAS_NORMALES = {
    "DR", "DRA", "JR", "PROF", "LIC", "SR", "SRA", "STA", "NTRA", "FCO", "ESC", "SUC",
    "PRIM", "FRACC", "NUM", "COL", "URB", "HRS", "MISC", "CIA", "AV", "AVE", "SN",
    "GPE", "HDZ", "PSIC", "ABTS", "INC",
}
# Palabras que a veces sí son una sigla o una marca ("Estacionamiento Profesores
# UP", "EST No. 10", "MZ Barrancos", "Pemex ES 1234"). Se dejan en mayúsculas
# solo si así las escribieron dentro de un nombre que no está todo en
# mayúsculas; en cualquier otro caso van con mayúscula inicial ("Car Wash").
SIGLA_O_PALABRA = {t.lower() for t in (
    "ALL", "CAR", "AXTEL", "GIRON",
    "ING", "CAP", "MA", "MR", "ST", "CDA", "FAM", "DOC", "EJ", "INT", "SEG", "EST",
    "MZ", "LT", "CO", "ES", "CD", "TEC",
    "INN", "BY", "ROMA", "EX", "FIT", "GO", "ONE", "PET", "PETS", "LE", "DO", "MAGÓN",
    "LAB", "CIMA", "TOP", "BE", "GIL", "VET", "ECO", "HA", "OTAY", "UP", "NOVA", "DA",
    "MY", "MORENA", "DI", "TO", "IL", "LO", "VIA", "MARCO", "UMAN", "FAMA", "ME", "OCA",
    "BOL", "MC", "MAC", "GUERO", "CID", "OH", "LUX", "YO", "MOY", "WE", "MERCO", "BRISA",
    "JOY", "MAT", "KI", "FU", "RO", "KIN", "FLY", "NOÉ", "GEN", "OLD", "REX", "DU", "PA",
    "ZOE", "EBEN", "EZER", "ANDA", "TAI", "ISA", "EK", "BETOS", "TAO", "LU", "SÍ", "AH",
    "BAM", "ASTRO", "PEKES", "LI", "PERI", "EMI", "FA", "IS", "MAQUE", "DANA", "SAM", "TAE",
    "MART",
)}
_fuera = ABREVIATURAS_NORMALES | {t.upper() for t in SIGLA_O_PALABRA}
_fuera |= {t + "." for t in _fuera}
ALLOWED -= _fuera
NO_SON_SIGLAS |= _fuera

# "Dr" y "Dra" llevan punto: "Consultorio Dr Juan" -> "Consultorio Dr. Juan".
ACCENT_FIXES.update({"dr": "Dr.", "dra": "Dra."})

# AGS (Aguascalientes) sí se respeta en mayúsculas: "Planta AGS 1", "Cedis AGS".
ALLOWED.add("AGS")
NO_SON_SIGLAS.discard("AGS")

# ---------------------------------------------------------------------------
# Dos arreglos respecto al JavaScript original, pedidos por Santiago
# ---------------------------------------------------------------------------
# 1) Las llaves de ACCENT_FIXES con espacio nunca se aplicaban: fixGrammar
#    corrige palabra por palabra, así que "circulo k" o "nuevo leon" jamás
#    coincidían y quedaban como "Circulo K" y "Nuevo Leon". Aquí se hace una
#    pasada previa por frases, de la más larga a la más corta.
FRASES = sorted((k for k in ACCENT_FIXES if " " in k), key=len, reverse=True)

# 2) Una inicial con punto ("Jorge A. Treviño") se convertía en la preposición
#    "a" porque LOWERS no distinguía el punto. Ahora se respeta la inicial.
_RE_INICIAL = re.compile(r"^[A-Za-zÀ-ÿ]\.$")


def es_inicial(w):
    """Una sola letra seguida de punto: es una inicial, no una palabra."""
    return bool(_RE_INICIAL.match(w))


# 3) Varias entradas del diccionario traen palabras de más respecto a su llave
#    ("palacio de hierro" -> "El Palacio de Hierro", "sams" -> "Sam's Club",
#    "aurrera" -> "Bodega Aurrerá", "extra" -> "Tiendas Extra"). Si el nombre
#    ya traía esas palabras, se duplicaban: "El Palacio de Hierro" acababa como
#    "El El Palacio de Hierro" y "Sams Club" como "Sam's Club Club". Aquí se
#    recorta lo que ya está puesto a un lado o al otro.
def _sin_duplicar(reemplazo, antes, despues):
    palabras = reemplazo.split(" ")
    if len(palabras) > 1:
        prev = [p for p in re.split(r"[\s\-]+", antes.strip()) if p]
        while len(palabras) > 1 and prev and palabras[0].lower() == prev[-1].lower():
            palabras.pop(0)
            prev.pop()
    if len(palabras) > 1:
        sig = [p for p in re.split(r"[\s\-]+", despues.strip()) if p]
        i = 0
        while len(palabras) > 1 and i < len(sig) and palabras[-1].lower() == sig[i].lower():
            palabras.pop()
            i += 1
    return " ".join(palabras)

# ---------------------------------------------------------------------------
# Port de fixGrammar
# ---------------------------------------------------------------------------
LETRA = "A-Za-zÀ-ÿ"          # las mismas clases que usa el JavaScript
_RE_BBVA = re.compile(r"\bBBVA\s+Bancomer\b", re.I)
_RE_PAN = re.compile(r"\bPAN\b")
# primera letra de cada palabra: inicio de cadena o tras uno de esos separadores
# se agregan ¡ ¿ y @ a los separadores: sin ellos "¡QUE TACOS!" quedaba
# "¡que Tacos!" y "@destination" no recuperaba su mayúscula
_RE_CAPITALIZA = re.compile(r"(?:^|[\s\-\(\"/“”&¡¿@]|'(?!s\b))([a-zÀ-ÿ])")
_RE_PALABRA = re.compile(r"([a-zA-ZÀ-ÿ.]+(?:'[a-zA-ZÀ-ÿ]+)?)")
_RE_PUNTOS = re.compile(r"[.,:;()\"“”]")
MARCA_INI = chr(0xE000)   # zona privada de Unicode: no aparece en nombres reales
MARCA_FIN = chr(0xE001)
_RE_MARCADOR = re.compile(MARCA_INI + r"(\d+)" + MARCA_FIN)
_RE_ATT = re.compile(r"\bat&t\b", re.I)
# 5) Lo que va entre corchetes se deja como está: son etiquetas, no palabras
#    ("Pemex [E] 08877"). El paso de minúsculas las aplastaba a "[e]".
_RE_CORCHETES = re.compile(r"\[[^\[\]]{1,24}\]")
# 4) Códigos con letras y números en mayúsculas ("Pemex - ES08877", "Tiendas 3B",
#    "C5", "5TO"): son claves o nombres de marca, no palabras, y el paso de
#    minúsculas los aplastaba ("Es08877", "3b"). Se protegen como las marcas.
_RE_CODIGO = re.compile("(^|[^" + LETRA + r"\d])([" + LETRA + r"\d]+)(?=[^" + LETRA + r"\d]|$)")


def es_codigo(tok):
    """Mezcla letras y números, toda en mayúsculas: ES08877, 3B, C5, 5TO."""
    if tok != tok.upper():
        return False
    return bool(_RE_SOLO_LETRAS.sub("", tok)) and any(ch.isdigit() for ch in tok)


def se_respeta(tok, a_gritos=False):
    """Palabra que se deja con las mayúsculas que ya traía (KM / Km, GAMA / Gama).

    Si viene toda en minúsculas no se protege: ahí no hay nada que respetar y
    le toca la mayúscula inicial como a cualquier palabra del nombre.

    Las de SIGLA_O_PALABRA solo se respetan cuando vienen en mayúsculas dentro
    de un nombre que no está escrito todo en mayúsculas (a_gritos).
    """
    if tok.lower() in RESPETAR_FORMA and tok != tok.lower():
        return True
    return (not a_gritos and len(tok) > 1 and tok == tok.upper()
            and tok.lower() in SIGLA_O_PALABRA)


def escrito_a_gritos(texto):
    """Nombre de dos o más palabras sin una sola minúscula ("CAR WASH EL GÜERO")."""
    if any(ch.islower() for ch in texto):
        return False
    return len([t for t in texto.split() if _RE_SOLO_LETRAS.sub("", t)]) >= 2


def _patron_keep():
    """Patrón con todas las marcas de KEEP_AS_IS, de la más larga a la más corta."""
    global _RE_KEEP
    if _RE_KEEP is None:
        piezas = "|".join(re.escape(t) for t in sorted(KEEP_AS_IS, key=len, reverse=True))
        _RE_KEEP = re.compile("(^|[^" + LETRA + "])(" + piezas + ")(?=[^" + LETRA + "]|$)")
    return _RE_KEEP


# ---------------------------------------------------------------------------
# Las palabras de la lista de calles también valen para places (4-dic-2026)
# ---------------------------------------------------------------------------
# Santiago pidió que la lista de calles mal escritas (palabras_mal_escritas.json)
# corrija también los nombres de places: "El Patio de Sebastian" -> "Sebastián".
# Esto SÍ se aparta de su userscript, que no trae esas palabras, así que va
# aparte de ACCENT_FIXES (que sigue siendo copia literal) y se puede apagar con
# USAR_ACENTOS_CALLES para comparar contra el JavaScript.
#   - Se busca sin acentos ni eñes, como en calles (Zuñiga -> Zúñiga).
#   - No se aplican las de "_solo_calles" (America, Vision, Union...): en places
#     salen dentro de nombres de empresa en inglés.
#   - No se corrige junto a su excepción ("Sebastian Bach", "Oscar Wilde") ni
#     junto a una palabra en inglés ("New Mexico", "Guardian Industries").
# La misma regla de excepciones la usa el escáner para las calles.
import json as _json
import os as _os
import unicodedata as _ud

USAR_ACENTOS_CALLES = True
ACENTOS_CALLES = {}       # forma sin acentos ni eñes -> forma correcta (solo las que valen en places)
EXCEPCIONES_ACENTO = {}   # palabra -> vecinas con las que no se corrige
VECINAS_EN_INGLES = set()
_RE_VECINA = re.compile("[" + LETRA + "]+")


def plano(s):
    """Minúsculas, sin acentos y con la eñe vuelta n."""
    s = _ud.normalize("NFD", s)
    s = "".join(c for c in s if _ud.category(c) != "Mn")
    return s.replace("ñ", "n").replace("Ñ", "N").lower()


def cargar_acentos_calles(ruta=None):
    """Lee palabras_mal_escritas.json. Devuelve cuántas palabras quedan para places."""
    ruta = ruta or _os.path.join(_os.path.dirname(_os.path.abspath(__file__)),
                                 "palabras_mal_escritas.json")
    try:
        with open(ruta, encoding="utf-8") as f:
            d = _json.load(f)
    except (OSError, ValueError):
        d = {}
    solo = {plano(k) for k in (d.get("_solo_calles") or {})}
    ACENTOS_CALLES.clear()
    ACENTOS_CALLES.update({plano(k): v for k, v in (d.get("palabras") or {}).items()
                           if plano(k) not in solo})
    EXCEPCIONES_ACENTO.clear()
    EXCEPCIONES_ACENTO.update({plano(k): {plano(x) for x in v}
                               for k, v in (d.get("_excepciones") or {}).items()})
    VECINAS_EN_INGLES.clear()
    VECINAS_EN_INGLES.update(plano(x) for x in (d.get("_vecinas_en_ingles") or []))
    return len(ACENTOS_CALLES)


def es_excepcion_de_acento(palabra_plana, antes, despues):
    """True si a esa palabra no se le pone acento por la que tiene al lado."""
    a = _RE_VECINA.findall(antes)
    d = _RE_VECINA.findall(despues)
    vecinas = {plano(a[-1])} if a else set()
    if d:
        vecinas.add(plano(d[0]))
    return bool(vecinas & VECINAS_EN_INGLES
                or vecinas & EXCEPCIONES_ACENTO.get(palabra_plana, set()))


cargar_acentos_calles()


# ---------------------------------------------------------------------------
# Dos reglas pedidas por Santiago el 20-dic-2026
# ---------------------------------------------------------------------------
# 1) Dos iniciales unidas por "&" van las dos en mayúscula: "A & E", "C & A",
#    "Transportadora A&M". Antes la "a", la "e", la "y" o la "o" se tomaban por
#    la preposición o la conjunción y salían propuestas como "A & e" o "a&M".
_RE_LETRA_O_NUM = re.compile("[" + LETRA + r"\d]")
_RE_INICIAL_ANTES_DE_Y = re.compile("(?:^|[^" + LETRA + r"\d])[" + LETRA + r"]\s*&\s*$")
_RE_INICIAL_DESPUES_DE_Y = re.compile(r"^\s*&\s*[" + LETRA + "](?![" + LETRA + r"\d])")


def inicial_con_y_comercial(texto, inicio, fin):
    """¿La letra suelta texto[inicio:fin] es una de dos iniciales unidas por "&"?"""
    if inicio > 0 and _RE_LETRA_O_NUM.match(texto[inicio - 1]):
        return False
    if fin < len(texto) and _RE_LETRA_O_NUM.match(texto[fin]):
        return False
    return bool(_RE_INICIAL_ANTES_DE_Y.search(texto[:inicio])
                or _RE_INICIAL_DESPUES_DE_Y.match(texto[fin:]))


# 2) "Ab." (con punto) es Abarrotes: "Ab. Irma" -> "Abarrotes Irma" y
#    "Ab.la familiar" -> "Abarrotes La Familiar". Sin punto no se toca, porque
#    "AB" también es el nombre de varias empresas ("AB Estructuras", "Librería AB").
_RE_AB_PUNTO = re.compile("(^|[^" + LETRA + r"\d.])ab\.(?![" + LETRA + r"\d]\.)[ \t]*", re.I)
NO_SON_SIGLAS.add("AB.")


def _abarrotes(m, texto):
    if texto[:m.start() + len(m.group(1))].rstrip().lower().endswith("abarrotes"):
        return m.group(1)      # "Abarrotes Ab. Lupita": ya lo dice, no se repite
    sigue = texto[m.end():m.end() + 1]
    return m.group(1) + "Abarrotes" + (" " if sigue.strip() else "")


def fix_grammar(texto):
    """Misma salida que fixGrammar() del userscript."""
    guardadas = []
    src = str(texto)
    a_gritos = escrito_a_gritos(src)
    src = _RE_AB_PUNTO.sub(lambda m: _abarrotes(m, src), src)

    def _guardar(m):
        marcador = MARCA_INI + str(len(guardadas)) + MARCA_FIN
        guardadas.append(m.group(2))
        return m.group(1) + marcador

    src = _patron_keep().sub(_guardar, src)

    def _guardar_codigo(m):
        tok = m.group(2)
        # pegada a un punto ("A.L.MA.") es parte de otra abreviatura: no se aparta
        if not es_codigo(tok) and not se_respeta(tok, a_gritos or m.group(1) == "."):
            return m.group(0)
        marcador = MARCA_INI + str(len(guardadas)) + MARCA_FIN
        guardadas.append(tok)
        return m.group(1) + marcador

    src = _RE_CODIGO.sub(_guardar_codigo, src)

    def _guardar_corchetes(m):
        marcador = MARCA_INI + str(len(guardadas)) + MARCA_FIN
        guardadas.append(m.group(0))
        return marcador

    src = _RE_CORCHETES.sub(_guardar_corchetes, src)

    s = _RE_BBVA.sub("BBVA", src)
    s = _RE_PAN.sub("%%%PAN%%%", s)
    s = _RE_CAPITALIZA.sub(lambda m: m.group(0).upper(), s.lower())

    # frases del diccionario (arreglo 1): se sustituyen antes de la pasada por
    # palabras y se guardan, para que esa pasada no las vuelva a tocar
    for frase in FRASES:
        patron = re.compile("(^|[^" + LETRA + "])(" + re.escape(frase) + ")"
                            "(?=[^" + LETRA + "]|$)", re.I)

        def _guardar_frase(m, frase=frase):
            marcador = MARCA_INI + str(len(guardadas)) + MARCA_FIN
            guardadas.append(_sin_duplicar(ACCENT_FIXES[frase],
                                           s[:m.start(2)], s[m.end(2):]))
            return m.group(1) + marcador

        s = patron.sub(_guardar_frase, s)

    original = s   # los desplazamientos se miden sobre la cadena de esta etapa

    def _palabra(m):
        w = m.group(1)
        offset = m.start(1)
        cl = _RE_PUNTOS.sub("", w)
        l = cl.lower()
        u = cl.upper()
        if len(w) == 1 and inicial_con_y_comercial(original, offset, offset + 1):
            return w.upper()   # "A & E": dos iniciales, no la preposición "a"
        if w.upper() in ALLOWED:
            return w.upper()
        if l in ACCENT_FIXES:
            return _sin_duplicar(ACCENT_FIXES[l], original[:offset], original[offset + len(w):])
        if u in ALLOWED:
            return u
        if USAR_ACENTOS_CALLES and w.rstrip(".") == cl:
            # palabra de la lista de calles: se le pone su acento o su eñe
            llave = plano(l)
            bien = ACENTOS_CALLES.get(llave)
            if bien and not es_excepcion_de_acento(
                    llave, original[:offset], original[offset + len(w):]):
                return bien + w[len(cl):]
        if es_inicial(w):
            return w.upper()   # arreglo 2: "Jorge A. Treviño" conserva la inicial
        if l in CONDITIONAL_ARTICLES:
            sub = original[:offset].strip()
            palabras = re.split(r"[\s-]+", sub)
            previa = palabras[-1].lower() if palabras else ""
            if previa in PREPOSITIONS:
                return l
            return w
        if l in LOWERS:
            if offset == 0:
                return w
            if original[offset - 1] == "&":
                return w
            previa1 = original[offset - 1] if offset - 1 >= 0 else ""
            previa2 = original[offset - 2] if offset - 2 >= 0 else ""
            if previa1 in ("-", "(", '"', "'"):
                return w
            if previa1 == " " and previa2 in ("-", "(", '"', "'"):
                return w
            return l
        return w

    s = _RE_PALABRA.sub(_palabra, original)
    s = s.replace("%%%pan%%%", "PAN")
    s = _RE_ATT.sub("AT&T", s)
    s = _RE_MARCADOR.sub(lambda m: guardadas[int(m.group(1))], s)
    return s


def necesita_correccion(texto):
    """Misma condición que needsGrammarFix() del userscript."""
    if not texto or len(texto) < 3:
        return False
    if texto in ALLOWED:
        return False
    return texto != fix_grammar(texto)


# ---------------------------------------------------------------------------
# Ayudas para la lista del panel
# ---------------------------------------------------------------------------
_RE_SOLO_LETRAS = re.compile("[^" + LETRA + "]")
_RE_VOCAL = re.compile("[aeiouáéíóúàèìòùäëïöüAEIOUÁÉÍÓÚÀÈÌÒÙÄËÏÖÜ]")
_RE_DIGITO = re.compile(r"\d")
# palabras cortas que salen en mayúsculas sin ser siglas ("DE", "LA", "THE")
_NO_SIGLAS = (LOWERS | CONDITIONAL_ARTICLES | PREPOSITIONS
              | {"the", "los", "las", "un", "una", "of"})


def _parece_sigla(tok):
    """¿Ese pedazo del nombre trae mayúsculas a propósito?

    Sí para las abreviaturas (GDL, UADY, CTM, C5, 3B) y para las marcas con
    mayúscula interna (BanBajio, AutoZone, iHop). No para las palabras largas
    en mayúsculas, que casi siempre son un nombre escrito a gritos
    ("FARMACIA FRANCESA"), ni para los artículos y preposiciones.
    """
    letras = _RE_SOLO_LETRAS.sub("", tok)
    if not letras or letras.lower() in _NO_SIGLAS:
        return False
    todo_mayus = tok == tok.upper()
    if _RE_DIGITO.search(tok) and todo_mayus:
        return True            # 3B, C5, G500
    if len(letras) < 2:
        return False
    if todo_mayus:
        # corta, o sin vocales: sigla. Larga y con vocales: nombre a gritos.
        return len(letras) <= 5 or not _RE_VOCAL.search(letras)
    return tok != tok.capitalize() and tok != tok.lower()


def siglas_aplastadas(antes, despues):
    """Siglas y marcas que la propuesta deja de respetar.

    Sirve para marcar esos renglones en el panel: casi siempre significan que
    a la lista de siglas permitidas le falta esa palabra, no que el nombre
    esté mal. Santiago las va agregando conforme salen.
    """
    def piezas(s):
        return [t for t in re.split(r"[\s\-/(),]+", s) if _RE_SOLO_LETRAS.sub("", t)]

    despues_piezas = piezas(despues)
    return [t for t in piezas(antes)
            if _parece_sigla(t) and t not in despues_piezas
            and t not in NO_SON_SIGLAS and t.upper() not in NO_SON_SIGLAS]
