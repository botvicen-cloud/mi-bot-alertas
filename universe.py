INDICES_Y_FUTUROS = ["SPY", "QQQ", "IWM", "SMH", "XLK", "XBI", "ARKK", "ES=F", "NQ=F", "RTY=F"]

ACCIONES_UNIVERSO = [
    # Mega Caps, IA, Cloud y Software
    "AAPL", "MSFT", "NVDA", "AMZN", "META", "GOOGL", "TSLA", "AVGO", "ORCL", "CRM",
    "ADBE", "NOW", "INTU", "PANW", "CRWD", "FTNT", "ZS", "NET", "DDOG", "SNOW",
    "MDB", "PLTR", "APP", "TTD", "HUBS", "TEAM", "WDAY", "VEEV", "ANSS", "CDNS",
    "SNPS", "PTC", "TYL", "DT", "OKTA", "CYBR", "TENB", "VRNS", "QLYS", "RPD",
    "S", "IOT", "GTLB", "ESTC", "AI", "SOUN", "PATH", "BRZE", "KVYO", "MNDY",
    "DOCU", "ZM", "TWLO", "BOX", "DBX", "FROG", "DOCN", "APPN", "PEGA", "MANH",
    # Semiconductores y Hardware
    "AMD", "QCOM", "TXN", "AMAT", "LRCX", "KLAC", "MU", "MRVL", "ARM", "SMCI",
    "ANET", "ASML", "TSM", "ON", "MPWR", "ENTG", "ALAB", "DELL", "HPE", "NTAP",
    "VRT", "ADI", "NXPI", "MCHP", "SWKS", "QRVO", "TER", "ACLS", "ONTO", "RMBS",
    "CRUS", "SYNA", "SLAB", "DIOD", "LSCC", "WOLF", "COHR", "LITE", "CIEN", "FN",
    "GLW", "KEYS", "TRMB", "ZBRA", "FLEX", "JBL", "CLS", "STX", "WDC", "PLAB",
    # Espacio, Cuántica, Drones y Tecnología Disruptiva
    "ASTS", "RKLB", "LUNR", "PL", "SPCE", "IONQ", "RGTI", "QUBT", "QBTS", "AVAV",
    "KTOS", "JOBY", "ACHR", "OUST", "LAZR", "INVZ", "AEVA", "SYM", "SERV", "RR",
    # Fintech, Cripto-Mineras y Plataformas Digitales
    "UBER", "ABNB", "DASH", "SHOP", "XYZ", "COIN", "HOOD", "AFRM", "SOFI", "UPST",
    "NU", "MELI", "SE", "CPNG", "SPOT", "NFLX", "DIS", "ROKU", "RBLX", "U",
    "TTWO", "EA", "PYPL", "TOST", "BILL", "FOUR", "GPN", "FIS", "FI", "ADP",
    "PAYX", "INTU", "IBKR", "SCHW", "LPLA", "RJF", "MSTR", "MARA", "RIOT", "CLSK",
    "IREN", "CORZ", "WULF", "HUT", "CIFR", "BITF", "BTBT", "CAN", "GDYN", "EPAM",
    "GLOB", "DAVA", "KODK", "DUOL", "COUR", "CHGG", "ETSY", "EBAY", "W", "CHWY",
    # Salud, Biotech y MedTech
    "LLY", "NVO", "UNH", "ISRG", "VRTX", "REGN", "AMGN", "GILD", "MRNA", "BNTX",
    "CRSP", "NTLA", "BEAM", "VKTX", "ALT", "HIMS", "TMDX", "RXRX", "GH", "AXGN",
    "PODD", "DXCM", "ALGN", "INSP", "IRTC", "GMED", "CELH", "BSX", "EW", "SYK",
    "MDT", "ABT", "TMO", "DHR", "A", "BIO", "TECH", "ILMN", "PACB", "TWST",
    "NTRA", "EXEL", "INCY", "BMRN", "ALNY", "SRPT", "IONS", "NBIX", "UTHR", "HALO",
    "PCVX", "INSM", "ROIV", "ARWR", "RARE", "FOLD", "ACAD", "PTCT", "KRTX", "CORT",
    # Consumo, Retail, Viajes y Restauración
    "COST", "WMT", "TGT", "HD", "LOW", "NKE", "LULU", "DECK", "ONON", "BIRK",
    "CROX", "ELF", "ULTA", "CMG", "CAVA", "SHAK", "WING", "DRI", "RCL", "CCL",
    "NCLH", "DAL", "UAL", "AAL", "LUV", "BKNG", "EXPE", "MAR", "HLT", "H",
    "CVNA", "CARG", "AN", "LAD", "PAG", "KMX", "ORLY", "AZO", "TSCO", "FIVE",
    "DG", "DLTR", "ROST", "TJX", "BURL", "GPS", "ANF", "AEO", "URBN", "RL",
    "TPR", "CPRI", "PVH", "VFC", "UAA", "SKX", "BOOT", "DKS", "ASO", "YETI",
    # Industria, Defensa, Energía Nuclear/Eléctrica y Materiales
    "GE", "GEV", "CAT", "DE", "URI", "PWR", "ETN", "EMR", "PH", "TT",
    "CARR", "GNRC", "AXON", "TDG", "HEI", "LMT", "NOC", "RTX", "GD", "BA",
    "HII", "LHX", "TXT", "BWXT", "CW", "WAB", "PCAR", "CMI", "AGCO", "OSK",
    "XOM", "CVX", "OXY", "DVN", "FANG", "EOG", "SLB", "HAL", "BKR", "VLO",
    "MPC", "PSX", "TRGP", "OKE", "WMB", "KMI", "ET", "EQT", "AR", "RRC",
    "CCJ", "UEC", "NXE", "DNN", "LEU", "SMR", "OKLO", "NNE", "VST", "CEG",
    "NRG", "TLN", "FSLR", "ENPH", "SEDG", "RUN", "NEE", "AES", "FCX", "SCCO",
    "NEM", "GOLD", "AEM", "WPM", "FNV", "PAAS", "AG", "HL", "AA", "CLF",
    "NUE", "STLD", "X", "MP", "ALB", "SQM", "LAC", "SGML", "CC", "DOW",
    # Financiero e Inmobiliario
    "JPM", "BAC", "GS", "MS", "C", "WFC", "BLK", "BX", "KKR", "APO",
    "ARES", "CG", "OWL", "BAM", "V", "MA", "AXP", "COF", "DFS", "SYF",
    "ALLY", "SOFI", "LC", "ENVA", "CACC", "PLD", "AMT", "EQIX", "DLR", "CCI"
]
