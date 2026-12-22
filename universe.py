INDICES_Y_FUTUROS = ["SPY", "QQQ", "IWM", "SMH", "XLK", "XBI", "ARKK", "ES=F", "NQ=F", "RTY=F"]

SECTORES_ETFS = ["SMH", "IGV", "XLK", "XBI", "XLF", "XLI", "XLE", "XLY", "XLB", "XLU", "XLC", "ITA"]

GRUPOS_UNIVERSO = {
    "IGV": [
        "MSFT", "ORCL", "CRM", "ADBE", "NOW", "INTU", "PANW", "CRWD", "FTNT", "ZS",
        "NET", "DDOG", "SNOW", "MDB", "PLTR", "APP", "TTD", "HUBS", "TEAM", "WDAY",
        "VEEV", "ANSS", "CDNS", "SNPS", "PTC", "TYL", "DT", "OKTA", "TENB", "VRNS",
        "QLYS", "RPD", "S", "IOT", "GTLB", "ESTC", "AI", "SOUN", "PATH", "BRZE",
        "KVYO", "MNDY", "DOCU", "ZM", "TWLO", "BOX", "DBX", "FROG", "DOCN", "APPN",
        "PEGA", "MANH", "U", "TTWO", "EA", "BILL", "EPAM", "GLOB", "DAVA"
    ],
    "XLK": [
        "AAPL", "ANET", "DELL", "HPE", "NTAP", "VRT", "KEYS", "TRMB", "ZBRA",
        "FLEX", "JBL", "CLS", "STX", "WDC", "PLAB", "GLW"
    ],
    "SMH": [
        "NVDA", "AVGO", "AMD", "QCOM", "TXN", "AMAT", "LRCX", "KLAC", "MU", "MRVL",
        "ARM", "SMCI", "ASML", "TSM", "ON", "MPWR", "ENTG", "ALAB", "ADI", "NXPI",
        "MCHP", "SWKS", "QRVO", "TER", "ACLS", "ONTO", "RMBS", "CRUS", "SYNA", "SLAB",
        "DIOD", "LSCC", "WOLF", "COHR", "LITE", "CIEN", "FN"
    ],
    "ITA": [
        "ASTS", "RKLB", "LUNR", "PL", "SPCE", "AVAV", "KTOS", "JOBY", "ACHR",
        "AXON", "TDG", "HEI", "LMT", "NOC", "RTX", "GD", "BA", "HII", "LHX", "TXT", "BWXT"
    ],
    "ARKK": [
        "IONQ", "RGTI", "QUBT", "QBTS", "OUST", "LAZR", "INVZ", "AEVA", "SYM", "SERV", "RR"
    ],
    "XLC": [
        "META", "GOOGL", "SPOT", "NFLX", "DIS", "ROKU", "RBLX", "DUOL", "COUR", "CHGG"
    ],
    "XLF": [
        "XYZ", "COIN", "HOOD", "AFRM", "SOFI", "UPST", "NU", "TOST", "FOUR", "GPN",
        "FIS", "ADP", "PAYX", "IBKR", "SCHW", "LPLA", "RJF", "MSTR", "MARA", "RIOT",
        "CLSK", "IREN", "CORZ", "WULF", "HUT", "CIFR", "BTBT", "CAN", "PYPL",
        "JPM", "BAC", "GS", "MS", "C", "WFC", "BLK", "BX", "KKR", "APO", "ARES",
        "CG", "OWL", "BAM", "V", "MA", "AXP", "COF", "SYF", "ALLY", "ENVA", "CACC",
        "PLD", "AMT", "EQIX", "DLR", "CCI"
    ],
    "XBI": [
        "LLY", "NVO", "UNH", "ISRG", "VRTX", "REGN", "AMGN", "GILD", "MRNA", "BNTX",
        "CRSP", "NTLA", "BEAM", "VKTX", "ALT", "HIMS", "TMDX", "RXRX", "GH", "AXGN",
        "PODD", "DXCM", "ALGN", "INSP", "IRTC", "GMED", "BSX", "EW", "SYK", "MDT",
        "ABT", "TMO", "DHR", "A", "BIO", "TECH", "ILMN", "PACB", "TWST", "NTRA",
        "EXEL", "INCY", "BMRN", "ALNY", "SRPT", "IONS", "NBIX", "UTHR", "HALO",
        "PCVX", "INSM", "ROIV", "ARWR", "RARE", "ACAD", "PTCT", "CORT"
    ],
    "XLY": [
        "AMZN", "TSLA", "UBER", "ABNB", "DASH", "SHOP", "MELI", "SE", "CPNG", "ETSY",
        "EBAY", "W", "CHWY", "CELH", "COST", "WMT", "TGT", "HD", "LOW", "NKE", "LULU",
        "DECK", "ONON", "BIRK", "CROX", "ELF", "ULTA", "CMG", "CAVA", "SHAK", "WING",
        "DRI", "RCL", "CCL", "NCLH", "BKNG", "EXPE", "MAR", "HLT", "H", "CVNA",
        "CARG", "AN", "LAD", "PAG", "KMX", "ORLY", "AZO", "TSCO", "FIVE", "DG",
        "DLTR", "ROST", "TJX", "BURL", "ANF", "AEO", "URBN", "RL", "TPR", "CPRI",
        "PVH", "VFC", "UAA", "BOOT", "DKS", "ASO", "YETI"
    ],
    "XLI": [
        "GE", "GEV", "CAT", "DE", "URI", "PWR", "ETN", "EMR", "PH", "TT", "CARR",
        "GNRC", "CW", "WAB", "PCAR", "CMI", "AGCO", "OSK", "DAL", "UAL", "AAL", "LUV", "KODK"
    ],
    "XLE": [
        "XOM", "CVX", "OXY", "DVN", "FANG", "EOG", "SLB", "HAL", "BKR", "VLO",
        "MPC", "PSX", "TRGP", "OKE", "WMB", "KMI", "ET", "EQT", "AR", "RRC"
    ],
    "XLU": [
        "CCJ", "UEC", "NXE", "DNN", "LEU", "SMR", "OKLO", "NNE", "VST", "CEG",
        "NRG", "TLN", "FSLR", "ENPH", "SEDG", "RUN", "NEE", "AES"
    ],
    "XLB": [
        "FCX", "SCCO", "NEM", "GOLD", "AEM", "WPM", "FNV", "PAAS", "AG", "HL",
        "AA", "CLF", "NUE", "STLD", "MP", "ALB", "SQM", "LAC", "SGML", "CC", "DOW"
    ]
}

SECTOR_MAP = {}
ACCIONES_UNIVERSO = []
for _etf, _tickers in GRUPOS_UNIVERSO.items():
    for _t in _tickers:
        if _t not in SECTOR_MAP:
            SECTOR_MAP[_t] = _etf
            ACCIONES_UNIVERSO.append(_t)
