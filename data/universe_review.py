"""Universe review, 2026-11-17 (CA, US, UK, ZA, ID, CN; HK is in universe.py).

Scope decided by Sean: metal ores, coal and uranium. Out: fertiliser, salt and potash, helium,
oil and gas, processors and fabricators, traders, mining contractors, other businesses, and codes
that no longer trade (acquired, delisted, ticker changed). Physical holders (Yellow Cake, Sprott
Physical Uranium) stay, tagged. Secondary listings stay, tagged.

How each line was decided: an investor review, then a Bloomberg check of every name on a
terminal (industry classification and listing status, read-only), then the company's own public
business description. Only the decision and the reason are recorded here — no licensed data.

Applied at load time by data/universe.py, so a rebuild of universes/*.json cannot undo it.
"""
import re

_FERT = "fertiliser / potash / salt — not a metal, coal or uranium miner"
_SERV = "mining contractor or services, no mine of its own"
_PROC = "processor or fabricator, no mine"
_TRADE = "metals or coal trading, no mine"
_GONE_A = "acquired — no longer trades"
_GONE_D = "delisted"
_GONE_T = "ticker changed — this code no longer trades"
_OIL = "oil and gas"
_OTHER = "not a mining business"
_DUP = "same company listed twice on this station"
_WARRANT = "warrant, not a share"

REMOVE: dict[str, dict[str, str]] = {
    "ca": {
        "ACX.TO": "ACT Energy Technologies — oil and gas drilling", "CAF.V": "Canaf Investments — investment company",
        "DAN.V": "Arianne Phosphate — " + _FERT, "NOP.CN": "Nevada Organic Phosphate — " + _FERT,
        "SALT.V": "Atlas Salt — " + _FERT,
        "CPS.V": "Canadian Premium Sand — frac sand", "FAR.TO": "Foraco — drilling contractor",
        "GEO.TO": "Geodrill — drilling contractor", "MDI.TO": "Major Drilling — drilling contractor",
        "FNR.V": "49 North Resources — asset manager", "HPQ.V": "HPQ Silicon — silicon processing",
        "IRO.V": "Inter-Rock Minerals — feed and building minerals", "LFST.V": "Lifeist Wellness — consumer health",
        "MET.V": "Metalore Resources — oil and gas", "NBM.V": "NEO Battery Materials — battery materials",
        "NTR.TO": "Nutrien — " + _FERT, "NVRO.V": "NVRO Metals — waste management",
        "PALI.V": "Palisades Goldcorp — investment company", "PLSR.V": "Pulsar Helium — helium",
        "PNE.TO": "Pine Cliff Energy — " + _OIL, "SKK.V": "Strikewell Energy — " + _OIL,
        "TIE.V": "Coloured Ties Capital — shell / asset manager", "TTG.V": "Trans Canada Gold — " + _OIL,
        "UNI.TO": "Unisync — apparel", "VGN.V": "Greencastle Resources — investment company",
        "WCE.V": "Wescan Energy — " + _OIL, "ISGI.V": "InsuraGuest Technologies — software",
        "MVY.H.V": "Moovly Media — software, halted", "JJJ.CN": "37 Capital — shell",
        "VYC.H.V": "Vanity Capital — shell / investment company", "HCC-H.V": "Hanna Capital — shell",
        "KEON.H.V": "Keon Capital — shell, " + _GONE_T, "ATX.V": "ATEX Resources — " + _DUP + " (ATX.TO kept)",
        "REVX.V": "Rev Exploration — helium and hydrogen (moved to the CSE in November 2026)",
        "NG.TO": "NovaGold — left the TSX in December 2026, trades on the NYSE only (NG, on the US station)",
        "TSK-WT.TO": "Talisker Resources — " + _WARRANT, "PME.TO": "Sentry Select Primary Metals — a fund, not a miner",
        "TECK-A.TO": "Teck class A — " + _DUP + " (class B kept)",
        **dict.fromkeys(["ADG.V", "AGA.V", "AU.V", "CYG.V", "ELY.V", "FOM.TO", "GTWO.TO", "LMR.V", "NGD.TO", "OLA.TO",
                         "PEGA.V", "QCX.V", "RBX.V", "RSH.CN", "RUP.TO", "RYE.V", "STRR.V", "VROY.V"], _GONE_A),
        **dict.fromkeys(["AII.TO", "GXX.V", "ICON.V", "MPVD.TO", "NZP.V", "RARE.V", "TKU.V", "URC.TO"], _GONE_D),
        **dict.fromkeys(["AFX.CN", "APMI.V", "BMET.V", "BOLT.CN", "CLM.V", "CMET.CN", "ETL-WT.V", "FCLI.V", "FMT.V",
                         "FNC.V", "FSY.TO", "GGA.V", "GGD-WT.TO", "GGLD.CN", "GLDS.CN", "GRAT.V", "GRHK.CN", "GUG.V",
                         "KSM.V", "LEO.CN", "MEX.V", "NEWD.CN", "NFG.V", "NILI.V", "ODV.V", "PGA.CN", "SGN.V", "SMRV.V",
                         "TXG.TO", "VAX.V", "WM.TO", "WRI.V"], _GONE_T),
    },
    "us": {
        "XCPT": "Xcana Petroleum — " + _OIL, "REVFF": "REV Exploration — helium", "BSAI": "BluSky AI — not a miner (OTC)",
        "CSTM": "Constellium — aluminium rolling, " + _PROC, "KALU": "Kaiser Aluminum — " + _PROC,
        "MTRN": "Materion — advanced materials, " + _PROC, "SXC": "SunCoke — coke making",
        "LEU": "Centrus — uranium enrichment, not mining", "GSM": "Ferroglobe — silicon metal smelting, " + _PROC,
        "CLF": "Cleveland-Cliffs — steelmaker", "EMAT": "Evolution Metals & Technologies — " + _TRADE,
        "WWR": "Westwater Resources — graphite processing", "OICT": "Oicintra — insurance",
        "BLLYF": "80 Mile plc OTC line — primary listing is 80M.L",
        "NTR": "Nutrien — " + _FERT, "MOS": "Mosaic — " + _FERT, "ICL": "ICL Group — " + _FERT,
        "IPI": "Intrepid Potash — " + _FERT, "CMP": "Compass Minerals — " + _FERT,
        "GOLD": "now Gold.com Inc, a precious-metals distributor (Barrick trades as B)",
        "AMKBY": "now the A.P. Moller-Maersk ADR — not a miner",
        "NOVN": "Novan — pharma, " + _GONE_T, "PTM": "platinum ETN — delisted",
        "SBGL": "Sibanye Gold ADR — delisted (SBSW kept)", "LAAC": "Lithium Americas (Argentina) — " + _GONE_T,
        "CEIX": "CONSOL — merged into Core Natural Resources (CNR)", "ARCH": "Arch — merged into Core Natural Resources (CNR)",
        "SAND": "Sandstorm Gold — " + _GONE_A, "NGD": "New Gold — " + _GONE_A, "ORLA": "Orla Mining — " + _GONE_A,
        "AGRTF": _GONE_T, "ODV": "Osisko Development — " + _GONE_T, "REE": "REE Automotive — not a miner",
        "UUUFF": "Uranium One OTC line — no trading",
        **dict.fromkeys(["BGLWW", "CRMLW", "FMSTW", "NAMMW", "NIOBW", "ODVWZ", "TMCWW"], _WARRANT),
    },
    "uk": {
        "CEY.L": "Centamin — " + _GONE_A, "HZM.L": "Horizonte Minerals — " + _GONE_D,
        "ZNWD.L": "Zinnwald Lithium — " + _GONE_A, "TM1.L": _GONE_T,
        "PLSR.L": "Pulsar Helium — helium", "HEX.L": "Helix Exploration — helium", "GEX.L": "Georgina Energy — helium / hydrogen",
        "ORCP.L": "Oracle Power — renewable energy", "CAPD.L": "Capital Ltd — drilling contractor",
        "0ICU.L": "DRDGOLD ADR line — " + _DUP, "AMGO.L": "Amigo Holdings — consumer finance",
        "CDL.L": "Cloudbreak Discovery — investment company", "CGO.L": "Contango Holdings — investment company",
        "GDP.L": "Goldplat — gold recovery and processing", "GEMR.L": "Gem Resources — financial services",
        "IRON.L": "Ironveld — processing", "SRES.L": "Sunrise Resources — industrial minerals, not metal",
        "SRVL.L": "Serval Resources — investment company",
    },
    "za": {
        "RNG.JO": "Randgold & Exploration — no operating mine (legal claims vehicle)",
        "AFT.JO": "Afrimat — construction materials",
    },
    "id": {
        "ALKA.JK": "Alakasa — aluminium, " + _PROC, "INAI.JK": "Indal Aluminium — " + _PROC,
        "UNTR.JK": "United Tractors — heavy equipment and contracting", "PTRO.JK": "Petrosea — " + _SERV,
        "DOID.JK": "BUMA — " + _SERV, "RMKO.JK": "Royaltama — " + _SERV, "SGER.JK": "Sumber Global Energy — " + _TRADE,
        "RMKE.JK": "RMK Energy — rail and port logistics", "ABMM.JK": "ABM Investama — " + _SERV,
        "MYOH.JK": "Samindo — " + _SERV, "UNIQ.JK": "Ulima Nitra — " + _SERV, "MINE.JK": "Sinar Terang Mandiri — " + _SERV,
        "DAAZ.JK": "Daaz Bara Lestari — " + _TRADE, "MITI.JK": "Mitra Investindo — shipping",
        "ITMA.JK": "Sumber Energi Andalan — holding, not a miner",
    },
    "cn": {
        **{t: _PROC for t in ["601137.SS", "601609.SS", "601677.SS", "601702.SS", "603876.SS", "603937.SS", "603978.SS",
                              "603271.SS", "688102.SS", "688231.SS", "688388.SS", "300930.SZ", "600255.SS", "603124.SS",
                              "001400.SZ", "000629.SZ", "000795.SZ", "002101.SZ", "002497.SZ", "300697.SZ", "301613.SZ",
                              "600172.SS"]},
        "601388.SS": "metal recycling", "000711.SZ": "engineering services",
        "600740.SS": "coking", "601015.SS": "coking", "600980.SS": "mining technology and chemicals, no mine",
        "600397.SS": "Jiangxi Tungsten Equipment (was Anyuan Coal) — sold its coal business in 2025-08, now makes "
                     "magnetic separators; no mine",
        "900948.SS": "Yitai Coal B share — " + _DUP, "000792.SZ": "Qinghai Salt Lake — " + _FERT,
        "000408.SZ": "Zangge Mining — " + _FERT, "600331.SS": "Sichuan Hongda — " + _FERT,
        "600098.SS": "Guangzhou Development — energy and trading", "600157.SS": "Wintime Energy — power generation",
        "600753.SS": "Haiqin Energy — fuel trading", "601061.SS": "CITIC Metal — " + _TRADE,
    },
}

# Same company, new listing: the old code froze on the day of the move and the station went on showing it as halted
# (2026-12-25: six companies, C$3.2bn together, one of them for three months). Old code -> new code, each from the
# company's own announcement. scripts/moved_listings.py looks for the next ones every week (reports/moved_listings.md).
# History stays under the old code; prices and averages of the new one come from Yahoo.
MOVED: dict[str, dict[str, str]] = {
    "ca": {
        "SCZ.V": "SCZ.TO",      # Santacruz Silver — TSX since 2026-09-21
        "HSTR.V": "HSTR.TO",    # Heliostar Metals — TSX since 2026-10-07
        "BRC.V": "BRC.TO",      # Blackrock Silver — TSX since 2026-10-15
        "FWZ.V": "FWZ.TO",      # Fireweed Metals — TSX since 2026-11-05
        "NAU.V": "NAU.TO",      # NevGold — TSX since 2026-12-01
        "GAL.V": "GAL.TO",      # Galantas Gold — TSX since 2026-12-15
        # These had lost their price altogether and stood at a neutral 50 (2026-12-25)
        "EDCU.V": "EDCU.TO",    # Edge Copper — graduated to the TSX
        "TALA.V": "TALA.TO",    # Talamore Mining (was Fuerte Metals) — TSX
        "GEN.V": "GEN.CN",      # Generation Uranium — CSE since 2026-07-24
        "CTG.V": "CTG.CN",      # Centenario Gold — CSE since 2026-07
        "LORD.V": "LORD.CN",    # St. James Gold — CSE
        "ZIGY.CN": "ZIGY.V",    # Stardust Metal — TSXV since 2026-09
        "BRO.V": "AZSC.V",      # Barksdale Resources — Arizona Standard Copper since 2026-12-14, 10 shares into 1
        "ISO.V": "ISO.TO", "MAI.V": "MAI.TO", "SLVR.V": "SLVR.TO", "SXGC.V": "SXGC.TO",     # new code already listed
    },
}

RENAMED = {"AZSC.V": "Arizona Standard Copper (was Barksdale Resources)"}

# (ticker, name, commodity, stage)
ADD: dict[str, list[tuple]] = {
    "ca": [("TXR.TO", "Torex Resources", "Gold", "Producer")],
    "uk": [("KAP.L", "Kazatomprom", "Uranium", "Major Producer"),
           ("ZIOC.L", "Zanaga Iron Ore", "Iron Ore", "Developer")],
    "id": [("ZINC.JK", "Kapuas Prima Coal", "Zinc/Lead", "Producer"),
           ("COAL.JK", "Black Diamond Resources", "Coal", "Producer")],
    "cn": [("002240.SZ", "Chengxin Lithium", "Lithium", "Producer"),
           ("001203.SZ", "Dazhong Mining", "Iron Ore", "Producer"),
           ("002192.SZ", "Youngy", "Lithium", "Producer"),
           ("000923.SZ", "HBIS Resources", "Iron Ore", "Producer"),
           ("600758.SS", "Liaoning Energy Industry", "Coal", "Producer"),
           ("000571.SZ", "Sundiro Holding", "Coal", "Producer"),
           ("001246.SZ", "Lygend Resources (A)", "Nickel", "Producer")],
}

# shown after the name: secondary listings, physical holders, dual listings
TAG = {
    "uk": {"YCA.L": "实物铀持有，不采矿", "KAP.L": "二次上市 · GDR"},
    "ca": {"U-UN.TO": "实物铀持有，不采矿"},
    "cn": {"001246.SZ": "A+H 两地上市"},
}


# ── Investor review v2, 2026-11-18 ─────────────────────────────────────────────────────────
# Scope again (metal ores, coal, uranium): potash, diamonds and gems, mining services are out.
_V2_REMOVE = {
    "ca": {**dict.fromkeys(["BUFF.V", "EPO-H.V", "GSP.V", "MLP.V", "SAGE.V"], "potash — " + _FERT),
           "DIAM.TO": "Star Diamond — diamonds, not a metal", "LUC.TO": "Lucara — diamonds, not a metal",
           "OGD.TO": "Orbit Garant — drilling contractor", "U-U.TO": "Sprott Physical Uranium USD line — " + _DUP},
    "us": {"GRO": "Brazil Potash — " + _FERT},
    "uk": {"GEM.L": "Gemfields — coloured gemstones", "GEMD.L": "Gem Diamonds — diamonds",
           "KDR.L": "Karelian Diamond — diamonds", "PDL.L": "Petra Diamonds — diamonds", "KP2.L": "Kore Potash — " + _FERT},
    "za": {"GML.JO": "Gemfields — coloured gemstones", "KP2.JO": "Kore Potash — " + _FERT},
    "cn": {"603979.SS": "金诚信 JCHX Mining Management — mining contractor and services"},
}
for _m, _d in _V2_REMOVE.items():
    REMOVE.setdefault(_m, {}).update(_d)

# CN/HK smelters (decided 2026-11-17, checked 2026-11-18 on reported revenue segments): a company whose segments
# include something upstream of smelting (alumina or bauxite, coal mining, ore concentrate) is integrated and
# stays, tagged 一体化; one whose segments are only smelted or refined metal, fabrication and trading is out.
_SMELTER = "pure smelter / refiner — no upstream segment"
_SMELTER_REMOVE = {
    "cn": {"000612.SZ": f"焦作万方 — {_SMELTER} (liquid aluminium, ingot, alloy)",
           "000751.SZ": f"锌业股份 — {_SMELTER} (cathode copper, zinc, lead)",
           "600531.SS": f"豫光金铅 — {_SMELTER} (lead smelting with silver, gold, copper recovery)"},
    "hk": {"0815.HK": f"中国白银 — {_SMELTER} (silver refining from recycled material, jewellery retail)"},
}
for _m, _d in _SMELTER_REMOVE.items():
    REMOVE.setdefault(_m, {}).update(_d)
_INTEGRATED = {
    "cn": ["601600.SS",   # 中国铝业 — alumina and energy (coal) segments
           "000807.SZ",   # 云铝股份 — no upstream segment, but its own Wenshan bauxite and alumina feed it in-house
           "000933.SZ",   # 神火股份 — coal mining segment
           "600961.SS",   # 株冶集团 — gold concentrate segment (own mine)
           "002532.SZ",   # 天山铝业 — alumina segment
           "600219.SS",   # 南山铝业 — alumina segment
           "002379.SZ"],  # 宏桥控股 — alumina segment
    "hk": ["2600.HK",     # 中国铝业 H — as 601600
           "1378.HK",     # 中国宏桥 — alumina segment
           "2788.HK",     # 创新实业 — alumina segment
           "2610.HK"],    # 南山铝业国际 — alumina refinery (Indonesia), single segment
}
for _m, _ts in _INTEGRATED.items():
    for _t in _ts:
        TAG.setdefault(_m, {})[_t] = "一体化"

# CN names labelled Aluminum that only process aluminium (profiles, foil, alloy, parts): no mine and no primary
# smelting, so out of scope (decided 2026-11-18; judged from each company's public business description).
_FAB = "aluminium processor — no mine, no primary smelting"
_ALU_FAB_REMOVE = {
    "002160.SZ": f"常铝股份 — {_FAB} (foil, heat-transfer materials)",
    "002333.SZ": f"罗普斯金 — {_FAB} (building profiles)",
    "002501.SZ": f"利源 — {_FAB} (extruded profiles)",
    "002540.SZ": f"亚太科技 — {_FAB} (automotive extrusions)",
    "002547.SZ": f"春兴精工 — {_FAB} (precision light-metal parts)",
    "002578.SZ": f"闽发铝业 — {_FAB} (building and industrial profiles)",
    "002824.SZ": f"和胜股份 — {_FAB} (extrusions for electronics and cars)",
    "002988.SZ": f"豪美新材 — {_FAB} (profiles, systems)",
    "002996.SZ": f"顺博合金 — {_FAB} (recycled aluminium alloy)",
    "003038.SZ": f"鑫铂股份 — {_FAB} (EV parts, solar frames, recycled aluminium)",
    "300337.SZ": f"银邦股份 — {_FAB} (clad and composite materials)",
    "300428.SZ": f"立中集团 — {_FAB} (casting alloys, wheels)",
    "300489.SZ": "光智科技 — infrared optics and optoelectronics, not mining",
    "300828.SZ": f"锐新科技 — {_FAB} (metal products)",
    "600361.SS": f"创新新材 — {_FAB} (profiles, rods, strip)",
    "600768.SS": f"富邦新材 — {_FAB} (regional profiles)",
    "688811.SS": f"有研复材 — {_FAB} (metal composites)",
}
REMOVE.setdefault("cn", {}).update(_ALU_FAB_REMOVE)
TAG["cn"].update({"600595.SS": "一体化",   # 中孚实业 — whole chain from its own energy to electrolytic aluminium
                  "600888.SS": "一体化"})  # 新疆众和 — energy, alumina, electrolytic aluminium, high-purity aluminium

# 'Diversified' -> the main metal (investor review v2): the metal each company names first in its own public
# business description of what it explores, mines or produces; the company name where the description names none.
RELABEL_V2: dict[str, dict[str, str]] = {
    "ca": {
        "AAG.V": "Silver",
        "ABA.V": "Uranium",
        "ACM.CN": "Tungsten",
        "ADDY.CN": "Gold",
        "AEF.V": "Manganese",
        "AFM.V": "Tin",
        "AGH-H.V": "Gold",
        "ALS.TO": "Copper",
        "ALTN.V": "Copper",
        "AME.V": "Copper",
        "AMY.V": "Lithium",
        "ANT.CN": "Silver",
        "APXC.CN": "Rare Earth",
        "ARA.TO": "Rare Earth",
        "AREE.CN": "Copper",
        "ARGL.CN": "Rare Earth",
        "ARMY.CN": "Silver",
        "ATMY.CN": "Copper",
        "ATOM.V": "Uranium",
        "AVE.CN": "Copper",
        "AVL.TO": "Aluminum",
        "AWCM.CN": "Lithium",
        "AWE.V": "Zinc",
        "AWR.CN": "Gold",
        "AZEM.V": "Gold",
        "AZR.V": "Copper",
        "B.V": "Gold",
        "BAD.CN": "Copper",
        "BAG.V": "Silver",
        "BARK.V": "Lithium",
        "BATT.CN": "Rare Earth",
        "BATX.CN": "Gold",
        "BEM.V": "Copper",
        "BKI.TO": "Iron Ore",
        "BKM.V": "Copper",
        "BLST.CN": "Uranium",
        "BM.V": "Molybdenum",
        "BMR.V": "Copper",
        "BONE.V": "Boron",
        "BRO.V": "Copper",
        "BULL.CN": "PGM",
        "BY.CN": "Lithium",
        "BYRG.CN": "Uranium",
        "CACR-A.CN": "Copper",
        "CACR.CN": "Copper",
        "CAMP.CN": "Gold",
        "CANU.CN": "Lithium",
        "CAPR.CN": "Gold",
        "CASC.CN": "Copper",
        "CAT.CN": "Uranium",
        "CC.CN": "Lead",
        "CDB.V": "Copper",
        "CDN.CN": "Lithium",
        "CDPR.V": "Zinc",
        "CELL.V": "Lithium",
        "CEO-H.V": "Gold",
        "CGM.V": "Gold",
        "CMP.CN": "Gold",
        "COPR.TO": "Copper",
        "COS.V": "Nickel",
        "COSA.V": "Copper",
        "CPL.V": "Copper",
        "CQX.CN": "Gold",
        "CRCL.CN": "Gold",
        "CRE.V": "Lithium",
        "CRI.V": "Antimony",
        "CRUZ.CN": "Cobalt",
        "CSR.CN": "Copper",
        "CUEX.V": "Copper",
        "CUPR.CN": "Copper",
        "CXC.CN": "Silver",
        "DBG.V": "Cobalt",
        "DEMC.CN": "Copper",
        "DLP.V": "Lead",
        "DMCU.V": "Copper",
        "DMX.V": "Vanadium",
        "DRC.CN": "Lithium",
        "DTWO.V": "Lithium",
        "EAGL.CN": "Uranium",
        "ECOR.TO": "Cobalt",
        "EDDY.V": "Cobalt",
        "EDM.V": "Zinc",
        "EFF.V": "Copper",
        "EGM.V": "Gold",
        "ELE.TO": "Gold",
        "ELEC.V": "Lithium",
        "ELEF.TO": "Gold",
        "EMET.CN": "Rare Earth",
        "EMN.V": "Manganese",
        "EMPR.V": "Gold",
        "ENRT.CN": "Lithium",
        "EPR.CN": "Graphite",
        "ERKA.CN": "Titanium",
        "ETL.V": "Lithium",
        "ETR.CN": "Gold",
        "EVI.V": "Copper",
        "EVNI.V": "Nickel",
        "EVR.CN": "Copper",
        "FAT.CN": "Uranium",
        "FCI.V": "Gold",
        "FEO.V": "Iron Ore",
        "FEX.V": "Gold",
        "FFM.TO": "Gold",
        "FIN.V": "Lithium",
        "FL.V": "Lithium",
        "FLCN.V": "Graphite",
        "FLM.CN": "Lithium",
        "FMS.V": "Graphite",
        "FNI.CN": "Nickel",
        "FOMO.CN": "Gold",
        "FOXT.V": "Copper",
        "FROG.V": "Gold",
        "FT.TO": "Gold",
        "FV-H.V": "Gold",
        "GAMA.V": "Uranium",
        "GBML.V": "Lithium",
        "GCC.CN": "Gold",
        "GCOM.V": "Uranium",
        "GCP.CN": "Gold",
        "GDN.CN": "Gold",
        "GEL.V": "Graphite",
        "GENM.TO": "Molybdenum",
        "GFT.CN": "Copper",
        "GGR.CN": "Lithium",
        "GLAD.V": "Copper",
        "GLO.TO": "Uranium",
        "GOCO.CN": "Copper",
        "GOH.CN": "Tungsten",
        "GOR.CN": "Gold",
        "GPH.V": "Graphite",
        "GPM.V": "Zinc",
        "GRBM.CN": "Copper",
        "GRD.V": "Lithium",
        "GRDM.V": "Nickel",
        "GRUV.CN": "Lithium",
        "GSTR.CN": "Nickel",
        "GTC.V": "Copper",
        "GURN.CN": "Uranium",
        "GXLD.CN": "Gold",
        "GXP.CN": "Nickel",
        "HTRC.CN": "Copper",
        "HUNT.CN": "Gold",
        "IDEX.V": "Copper",
        "ILC.V": "Lithium",
        "ILI.V": "Lithium",
        "INTG.CN": "Gallium",
        "ISP.CN": "Gold",
        "IZN.V": "Zinc",
        "IZZ.V": "Gold",
        "KBX.CN": "Copper",
        "KC.V": "Copper",
        "KENY.CN": "Silver",
        "KIRO.V": "Gold",
        "KLT-H.V": "Gold",
        "KNG.V": "Silver",
        "LAR.TO": "Lithium",
        "LBNK.V": "Lithium",
        "LCR.CN": "Lithium",
        "LEM.V": "Graphite",
        "LFLR.CN": "Gold",
        "LGHT.CN": "Gold",
        "LGO.TO": "Vanadium",
        "LI.V": "Lithium",
        "LIB.V": "Lithium",
        "LIBR.CN": "Lithium",
        "LIFT.V": "Lithium",
        "LINE.CN": "Lithium",
        "LION.CN": "Graphite",
        "LIT.V": "Lithium",
        "LITS.CN": "Lithium",
        "LMCU.TO": "Copper",
        "LSD-H.V": "Uranium",
        "LTH.V": "Lithium",
        "LUNR.TO": "Copper",
        "M.CN": "Uranium",
        "MANN.CN": "Lithium",
        "MAV.CN": "Lithium",
        "MAXM.CN": "Tungsten",
        "MAXX.CN": "Lithium",
        "MEDA.CN": "Silver",
        "MEGA.CN": "Gold",
        "MEO.CN": "Lithium",
        "MERC.CN": "Silver",
        "MERG.V": "Lithium",
        "MGMA.V": "Copper",
        "MILI.CN": "Antimony",
        "MINE.V": "Nickel",
        "MKA.V": "Rare Earth",
        "MMA.V": "Copper",
        "MOG.V": "Copper",
        "MOLY.TO": "Molybdenum",
        "MON.V": "Gold",
        "MONI.CN": "Antimony",
        "MOO.V": "Molybdenum",
        "MOON.V": "Zinc",
        "MQM.V": "Nickel",
        "MRZL.V": "Rare Earth",
        "MSG.V": "Gold",
        "MSM.CN": "Copper",
        "MT.V": "Lithium",
        "MYR.CN": "Antimony",
        "NAM.V": "PGM",
        "NATO.CN": "Copper",
        "NBLC.V": "Copper",
        "NBY.V": "Niobium",
        "NCF.TO": "Tungsten",
        "NCP.V": "Nickel",
        "NCX.V": "Copper",
        "NDM.TO": "Copper",
        "NED.V": "Silver",
        "NEV.V": "Gold",
        "NEW-H.V": "Gold",
        "NEXM.V": "Copper",
        "NEXT.TO": "Graphite",
        "NEXX.CN": "Tungsten",
        "NGC.V": "Graphite",
        "NICN.V": "Nickel",
        "NICO.CN": "Nickel",
        "NICU.TO": "Nickel",
        "NINE.CN": "Lead",
        "NIO.V": "Uranium",
        "NIOB.CN": "Uranium",
        "NIX.CN": "Nickel",
        "NKL.V": "Nickel",
        "NMB.V": "Copper",
        "NMC.V": "Gold",
        "NNX.V": "Nickel",
        "NOAL.V": "Lithium",
        "NOP.CN": "Silver",
        "NOU.TO": "Graphite",
        "NQC.V": "Lithium",
        "NRDX.CN": "Lithium",
        "NRED.CN": "Copper",
        "NRM.V": "Lithium",
        "NSJ.CN": "Antimony",
        "NT.CN": "Gold",
        "NTMC.CN": "Rare Earth",
        "NTX.V": "Rare Earth",
        "NUKE.CN": "Uranium",
        "NVLH.V": "Lithium",
        "NVPC.CN": "Gold",
        "NWX.V": "Copper",
        "OCEN.V": "Nickel",
        "OMGA.CN": "Gold",
        "OSM.V": "Silver",
        "OWLI.CN": "Lithium",
        "PCA.TO": "Gold",
        "PE.V": "Lithium",
        "PEMC.V": "Copper",
        "PLTO.CN": "Gold",
        "PMAX.CN": "Rare Earth",
        "PMI.V": "Nickel",
        "POWR.CN": "Lithium",
        "PRCG.CN": "Gold",
        "PRIZ.CN": "Gold",
        "PRR.CN": "Copper",
        "PSE.CN": "Zinc",
        "PSIL.CN": "Silver",
        "PURE.CN": "Copper",
        "PWM.V": "Lithium",
        "QB.CN": "Copper",
        "QBAT.CN": "Lithium",
        "QREE.CN": "Rare Earth",
        "QTWO.V": "Lithium",
        "QURI.V": "Copper",
        "REDC.CN": "Copper",
        "REE.V": "Uranium",
        "REG.V": "Copper",
        "RI.CN": "Silver",
        "RKL.CN": "Gold",
        "RMES.CN": "Copper",
        "ROAD.CN": "Silver",
        "RSG.CN": "Gold",
        "RTH.V": "Zinc",
        "RUU.CN": "Gold",
        "S.TO": "Nickel",
        "SAG.V": "Copper",
        "SAGA.V": "Uranium",
        "SASQ.CN": "Copper",
        "SCM.CN": "Titanium",
        "SCMI.V": "Copper",
        "SCU.CN": "Gold",
        "SCY.V": "Scandium",
        "SEND.V": "Copper",
        "SGML.V": "Lithium",
        "SHOW.CN": "Gold",
        "SICO.V": "Silver",
        "SILV.V": "Silver",
        "SKEL.V": "Uranium",
        "SKUL.CN": "Gold",
        "SL.CN": "Lithium",
        "SLA.CN": "Silver",
        "SLR.TO": "Zinc",
        "SLV.CN": "Silver",
        "SLZ.CN": "Zinc",
        "SME.V": "Nickel",
        "SMY.V": "Rare Earth",
        "SPC.V": "Nickel",
        "SPRK.CN": "Lithium",
        "SR.V": "Vanadium",
        "SRAN.CN": "Gold",
        "SRQ.V": "Nickel",
        "SRS.CN": "Gold",
        "STAR.CN": "Gold",
        "STCU.CN": "Copper",
        "STGX.CN": "Nickel",
        "STK.CN": "Gold",
        "STS.V": "Graphite",
        "STUV.V": "Gold",
        "SUR.CN": "Gold",
        "SVB.TO": "Silver",
        "SX.CN": "Nickel",
        "SYH.V": "Uranium",
        "TECK-B.TO": "Copper",
        "TERA.CN": "Gold",
        "TEX.CN": "Lithium",
        "TI.TO": "Zinc",
        "TICO.CN": "Copper",
        "TITI.V": "Silver",
        "TLO.TO": "Nickel",
        "TMAS.CN": "Titanium",
        "TMET.V": "Copper",
        "TMIN.CN": "Copper",
        "TMQ.TO": "Copper",
        "TN.CN": "Nickel",
        "TOC.CN": "Gold",
        "TRAC.CN": "Uranium",
        "TRCG.V": "Gold",
        "TRO.V": "Silver",
        "TUNG.V": "Tungsten",
        "USCM.CN": "Rare Earth",
        "USLI.CN": "Lithium",
        "UTWO.V": "Uranium",
        "UX.CN": "Uranium",
        "VAND.V": "Vanadium",
        "VC-X.CN": "Gold",
        "VCV.V": "Gold",
        "VEC-H.V": "Vanadium",
        "VLD.V": "Lithium",
        "VLTA.CN": "Gallium",
        "VMET.TO": "Silver",
        "VMXX.V": "Gold",
        "VOLT.CN": "Nickel",
        "VRDN.CN": "Copper",
        "VRTX.CN": "Uranium",
        "VTEN.V": "Copper",
        "VTT.V": "Lead",
        "WBGD.CN": "Gold",
        "WEST.CN": "Gold",
        "WSR.CN": "Tungsten",
        "Z-H.V": "Zinc",
        "ZNG.V": "Zinc",
        "ZNX.V": "Zinc",
    },
    "cn": {
        "000426.SZ": "Silver",
        "000688.SZ": "Zinc",
        "000751.SZ": "Zinc",
        "000758.SZ": "Aluminum",
        "000762.SZ": "Copper",
        "000962.SZ": "Tantalum",
        "000969.SZ": "Rare Earth",
        "001257.SZ": "Molybdenum",
        "002114.SZ": "Lead",
        "002149.SZ": "Titanium",
        "002171.SZ": "Copper",
        "002428.SZ": "Gallium",
        "002716.SZ": "Silver",
        "002738.SZ": "Lithium",
        "002842.SZ": "Tungsten",
        "002978.SZ": "Titanium",
        "301026.SZ": "PGM",
        "301219.SZ": "Cobalt",
        "600301.SS": "Tin",
        "600456.SS": "Titanium",
        "600531.SS": "Lead",
        "600714.SS": "Lithium",
        "600961.SS": "Zinc",
        "601121.SS": "Iron Ore",
        "603399.SS": "Lithium",
        "603505.SS": "Lithium",
        "688750.SS": "Titanium",
        "688811.SS": "Aluminum",
    },
    "hk": {
        "0601.HK": "Rare Earth",
        "2237.HK": "Graphite",
        "3833.HK": "Nickel",
        "8028.HK": "Gold",
    },
    "id": {
        "ANTM.JK": "Nickel",
        "DKFT.JK": "Nickel",
        "IFSH.JK": "Nickel",
        "SMGA.JK": "Nickel",
    },
    "uk": {
        "1SN.L": "Tin",
        "80M.L": "Titanium",
        "AAL.L": "Copper",
        "ACG.L": "Gold",
        "AFP.L": "Copper",
        "AMG.L": "Gold",
        "ARCM.L": "Copper",
        "ARK.L": "Gold",
        "ARS.L": "Copper",
        "ATM.L": "Lithium",
        "ATN.L": "Tin",
        "AYM.L": "Copper",
        "BEM.L": "Iron Ore",
        "BHL.L": "Lithium",
        "BHP.L": "Copper",
        "BRES.L": "Graphite",
        "BZT.L": "Copper",
        "CHF.L": "Copper",
        "CLA.L": "Nickel",
        "CMET.L": "Titanium",
        "CTL.L": "Lithium",
        "ECOR.L": "Cobalt",
        "EMH.L": "Lithium",
        "EST.L": "Gold",
        "FAR.L": "Vanadium",
        "FCM.L": "Gold",
        "FDR.L": "Gold",
        "FRG.L": "Lithium",
        "GFM.L": "Zinc",
        "GLEN.L": "Copper",
        "GLR.L": "Zinc",
        "GROC.L": "Graphite",
        "GWMO.L": "Tungsten",
        "HREE.L": "Rare Earth",
        "IMC.L": "Copper",
        "JAN.L": "Gold",
        "JLP.L": "PGM",
        "KAV.L": "Nickel",
        "KDNC.L": "Rare Earth",
        "KEN.L": "Nickel",
        "KOD.L": "Lithium",
        "LND.L": "Nickel",
        "MET1.L": "Uranium",
        "MKA.L": "Rare Earth",
        "MNO.L": "Manganese",
        "NFM.L": "Copper",
        "PALM.L": "Copper",
        "POW.L": "Nickel",
        "PRE.L": "Rare Earth",
        "PREM.L": "Lithium",
        "PXC.L": "Copper",
        "RBW.L": "Rare Earth",
        "RIO.L": "Iron Ore",
        "RMR.L": "Tin",
        "RRR.L": "Gold",
        "S32.L": "Manganese",
        "SAV.L": "Lithium",
        "SKA.L": "Coal",
        "SML.L": "Iron Ore",
        "SVML.L": "Titanium",
        "SWT.L": "Tantalum",
        "TERA.L": "Rare Earth",
        "TGR.L": "Graphite",
        "THR.L": "Uranium",
        "TUN.L": "Tungsten",
        "TYM.L": "Copper",
        "UMR.L": "Copper",
        "URU.L": "Nickel",
    },
    "us": {
        "AABB": "Gold",
        "ACRL": "Gold",
        "ALM": "Tungsten",
        "ALOY": "Rare Earth",
        "AMLM": "Gold",
        "ARAAF": "Rare Earth",
        "ATCMF": "Copper",
        "AUMC": "Copper",
        "BHP": "Copper",
        "BKIRF": "Iron Ore",
        "BMM": "Zinc",
        "CAMZF": "Copper",
        "CAXPF": "Copper",
        "CHNR": "Lead",
        "CLRSF": "Copper",
        "CRML": "Lithium",
        "CSRNF": "Zinc",
        "ELE": "Gold",
        "ELVR": "Lithium",
        "FMST": "Uranium",
        "FNUC": "Uranium",
        "FURY": "Gold",
        "FYIRF": "Aluminum",
        "GLARF": "Uranium",
        "GLNCY": "Copper",
        "IPX": "Titanium",
        "LAR": "Lithium",
        "LGO": "Vanadium",
        "LINMF": "Lithium",
        "LZM": "Nickel",
        "MAXXF": "Lithium",
        "MEDAF": "Silver",
        "MTA": "Gold",
        "NALG": "Gold",
        "NATBF": "Gold",
        "NEXA": "Zinc",
        "NEXM": "Copper",
        "NGLOY": "Copper",
        "NICM": "Gold",
        "NMG": "Graphite",
        "NVA": "Gold",
        "NWPG": "Gold",
        "REA": "Rare Earth",
        "RIO": "Iron Ore",
        "ROYIF": "Silver",
        "RREE": "Gold",
        "RYOOF": "Silver",
        "SAMMF": "Nickel",
        "SBMT": "Silver",
        "SCZM": "Silver",
        "SKE": "Gold",
        "SLMLF": "Gold",
        "SNNAF": "PGM",
        "SPMTF": "Gold",
        "SRCAF": "Gold",
        "SSMR": "Silver",
        "THORF": "Uranium",
        "TII": "Zinc",
        "TLOFF": "Nickel",
        "UAMY": "Antimony",
        "USAR": "Rare Earth",
        "VALE": "Iron Ore",
        "VMET": "Silver",
        "VMSXF": "Lead",
        "VZLA": "Silver",
        "XPL": "Zinc",
        "XTPT": "Antimony",
    },
    "za": {
        "AGL.JO": "Copper",
        "APH.JO": "Tin",
        "ARI.JO": "PGM",
        "BHG.JO": "Copper",
        "GLN.JO": "Copper",
        "MTU.JO": "PGM",
        "ORN.JO": "Copper",
        "S32.JO": "Manganese",
        "SKA.JO": "Coal",
    },
}
_V2_SCOPE = {
    "EONE.CN": "hydrogen — outside metal ores, coal, uranium",
    "HDRO.V": "hydrogen — outside metal ores, coal, uranium",
    "QIMC.CN": "hydrogen — outside metal ores, coal, uranium",
    "KCLI.CN": "potash — outside metal ores, coal, uranium",
    "NWI.CN": "phosphate — outside metal ores, coal, uranium",
    "PHOS.CN": "phosphate — outside metal ores, coal, uranium",
    "RUN-H.V": "oil and gas — outside metal ores, coal, uranium",
    "SI.CN": "silica — outside metal ores, coal, uranium",
    "OMEX": "seabed phosphate and shipwreck salvage — outside metal ores, coal, uranium",
}
for _t, _why in _V2_SCOPE.items():
    REMOVE.setdefault("us" if "." not in _t else "ca", {})[_t] = _why

# Physical holders: shown, never graded or ranked (they hold the commodity, they do not mine it)
PHYSICAL: dict[str, set[str]] = {"ca": {"U-UN.TO", "VAND.V"}, "uk": {"YCA.L"}}

# Secondary listings of a company whose primary listing is on another station: shown, not graded,
# linked to the primary. Pairs found by matching the full company name across CA↔US and UK↔ZA;
# primary = the station of the company's home country (public company profile), else the line that
# trades more; BHP and South32 are primary on the ASX (AU station).
SECONDARY: dict[str, dict[str, tuple[str, str]]] = {
    "ca": {
        "AUMN.TO": ("us", "AUMN"),
        "CDE.TO": ("us", "CDE"),
        "CNL.TO": ("us", "CNL"),
        "EFR.TO": ("us", "UUUU"),
        "EU.V": ("us", "EU"),
        "IAU.TO": ("us", "IAUX"),
        "IE.TO": ("us", "IE"),
        "LAR.TO": ("us", "LAR"),
        "PPTA.TO": ("us", "PPTA"),
        "SLR.TO": ("us", "XPL"),
        "SSRM.TO": ("us", "SSRM"),
        "URE.TO": ("us", "URG"),
        "VGZ.TO": ("us", "VGZ"),
        "VOXR.TO": ("us", "VOXR"),
    },
    "uk": {
        "BHP.L": ("au", "BHP.AX"),
        "PAF.L": ("za", "PAN.JO"),
        "TGA.L": ("za", "TGA.JO"),
        "VALT.L": ("za", "VAL.JO"),
    },
    "us": {
        "AAUC": ("ca", "AAUC.TO"),
        "ABNAF": ("ca", "ABM.V"),
        "AEC": ("ca", "AEC.V"),
        "AEM": ("ca", "AEM.TO"),
        "AG": ("ca", "AG.TO"),
        "AGI": ("ca", "AGI.TO"),
        "ARAAF": ("ca", "ARA.TO"),
        "ARIS": ("ca", "ARIS.TO"),
        "ATCMF": ("ca", "ATY.V"),
        "AYA": ("ca", "AYA.TO"),
        "B": ("ca", "ABX.TO"),
        "BKIRF": ("ca", "BKI.TO"),
        "BMM": ("ca", "MOON.V"),
        "BTG": ("ca", "BTO.TO"),
        "CAMZF": ("ca", "COR.V"),
        "CAXPF": ("ca", "DCOP.V"),
        "CCJ": ("ca", "CCO.TO"),
        "CGAU": ("ca", "CG.TO"),
        "CSRNF": ("ca", "ROX.V"),
        "DNN": ("ca", "DML.TO"),
        "EGO": ("ca", "ELD.TO"),
        "ELBM": ("ca", "ELBM.V"),
        "ELE": ("ca", "ELE.TO"),
        "EQX": ("ca", "EQX.TO"),
        "ERO": ("ca", "ERO.TO"),
        "EXK": ("ca", "EDR.TO"),
        "FNV": ("ca", "FNV.TO"),
        "FQVLF": ("ca", "FM.TO"),
        "FSM": ("ca", "FVI.TO"),
        "FURY": ("ca", "FURY.TO"),
        "GAU": ("ca", "GAU.TO"),
        "GLDG": ("ca", "GOLD.TO"),
        "HBM": ("ca", "HBM.TO"),
        "HSLV": ("ca", "HSLV.TO"),
        "IAG": ("ca", "IMG.TO"),
        "ISOU": ("ca", "ISO.TO"),
        "ITRG": ("ca", "ITR.V"),
        "KGC": ("ca", "K.TO"),
        "KLGDF": ("ca", "KALO.V"),
        "KNXFF": ("ca", "KNOX.V"),
        "LAC": ("ca", "LAC.TO"),
        "LGO": ("ca", "LGO.TO"),
        "LMEFF": ("ca", "LME.V"),
        "LUNMF": ("ca", "LUN.TO"),
        "MAKO": ("ca", "MKO.V"),
        "MINE": ("ca", "MFG.V"),
        "MTA": ("ca", "MTA.V"),
        "MUX": ("ca", "MUX.TO"),
        "NAK": ("ca", "NDM.TO"),
        "NEWP": ("ca", "NUAG.TO"),
        "NEXM": ("ca", "NEXM.V"),
        "NHAWF": ("ca", "NAR.V"),
        "NICM": ("ca", "NIM.V"),
        "NKOSF": ("ca", "LAB.V"),
        "NMG": ("ca", "NOU.TO"),
        "NXE": ("ca", "NXE.TO"),
        "OGC": ("ca", "OGC.TO"),
        "OR": ("ca", "OR.TO"),
        "PAAS": ("ca", "PAAS.TO"),
        "PLG": ("ca", "PTM.TO"),
        "RYOOF": ("ca", "RYO.V"),
        "SA": ("ca", "SEA.TO"),
        "SCZM": ("ca", "SCZ.TO"),
        "SGML": ("ca", "SGML.V"),
        "SKE": ("ca", "SKE.TO"),
        "SLI": ("ca", "SLI.V"),
        "SLMLF": ("ca", "APX.V"),
        "SLSR": ("ca", "SLS.TO"),
        "SNNAF": ("ca", "SIEN.V"),
        "SVM": ("ca", "SVM.TO"),
        "TECK": ("ca", "TECK-B.TO"),
        "TFPM": ("ca", "TFPM.TO"),
        "THM": ("ca", "ITH.TO"),
        "TII": ("ca", "TI.TO"),
        "TLOFF": ("ca", "TLO.TO"),
        "TMQ": ("ca", "TMQ.TO"),
        "TOMXF": ("ca", "TOM.V"),
        "USAS": ("ca", "USA.TO"),
        "VMET": ("ca", "VMET.TO"),
        "VZLA": ("ca", "VZLA.TO"),
        "WCUFF": ("ca", "WCU.V"),
        "WPM": ("ca", "WPM.TO"),
        "WRN": ("ca", "WRN.TO"),
    },
    "za": {
        "AGL.JO": ("uk", "AAL.L"),
        "BHG.JO": ("au", "BHP.AX"),
        "GLN.JO": ("uk", "GLEN.L"),
        "S32.JO": ("au", "S32.AX"),
    },
}

STATION_URL = {"ca": "https://ca-mining-screener.streamlit.app/", "us": "https://us-mining-screener.streamlit.app/",
               "uk": "https://uk-mining-screener.streamlit.app/", "za": "https://za-mining-screener.streamlit.app/",
               "id": "https://id-mining-screener.streamlit.app/", "hk": "https://hk-mining-screener.streamlit.app/",
               "cn": "https://cn-mining-screener.streamlit.app/", "au": "https://meta-mining-screener.streamlit.app/"}
STATION_ZH = {"ca": "加拿大站", "us": "美国站", "uk": "英国站", "za": "南非站", "id": "印尼站", "hk": "香港站",
              "cn": "A 股站", "au": "澳洲站"}


def not_graded(market: str | None) -> dict[str, tuple[str, str | None]]:
    """ticker -> (label, link) for names shown but not graded on this station."""
    out = {t: ("实物持有", None) for t in PHYSICAL.get(market or "", set())}
    for t, (st, primary) in SECONDARY.get(market or "", {}).items():
        out[t] = (f"副上市 · 主上市 {primary}（{STATION_ZH[st]}）", STATION_URL[st])
    return out


# Wrong labels, fixed whatever they currently say (2026-11-18): 中色股份 mines lead-zinc; 宝武镁业 mines and
# smelts magnesium. Both had come in as Aluminum.
RELABEL_FIX: dict[str, dict[str, str]] = {
    "cn": {"000758.SZ": "Zinc/Lead", "002182.SZ": "Magnesium"},
    # 2026-12-25, from each company's own description and 2026 results (the name does not say it)
    "ca": {"ATX.TO": "Copper",           # ATEX — Valeriano copper-gold, resource stated in copper equivalent
           "AEMC.V": "Nickel",           # Alaska Energy Metals — Nikolai nickel project
           "AEC.V": "Uranium",           # Anfield Energy — uranium and vanadium, Shootaring Canyon mill
           "AAZ.V": "Uranium",           # Azincourt Energy — uranium exploration
           "ATY.V": "Copper/Gold",       # Atico Mining — El Roble copper-gold mine
           "COR.V": "Copper",            # Camino Minerals — Los Chapitos, Puquios copper
           "ROX.V": "Zinc/Copper",       # Canstar Resources — Mary March (Buchans) zinc-copper sulphides
           "AYA.TO": "Silver",           # Aya Gold & Silver — Zgounder silver mine
           "AUMN.TO": "Gold/Silver",     # Golden Minerals — gold targets in Argentina; was PGM
           "NGEX.TO": "Copper/Gold",     # NGEx — Lunahuasi, Los Helados
           "EM.V": "Copper/Zinc",        # Errington Metals — Sudbury Basin; was PGM, like the next two
           "CAM.V": "Copper/Gold",       # Cascadia Minerals — Carmacks
           "VML.V": "Silver",            # Viscount Mining — Silver Cliff, Colorado
           "INTR.V": "Copper",           # Intrepid Metals — Corral Copper, Arizona
           "FVI.TO": "Gold/Silver"},     # Fortuna Mining — about 86 % of 2026-Q3 sales is gold
    "us": {"FSM": "Gold/Silver",         # the same company
           "NAK": "Copper/Gold",         # Northern Dynasty — Pebble
           "SLSR": "Copper",             # Solaris Resources — Warintza; was PGM, like the next three
           "ITRG": "Gold",               # Integra Resources — Florida Canyon, DeLamar
           "MUX": "Gold/Silver",         # McEwen
           "NHAWF": "Gold",              # North Arrow Minerals — Kraaipan gold project, Botswana
           "SIND": "Silver",             # Sinda — silver discovery in Mexico, listed 2026-06; was PGM
           "GMTL": "Tungsten",           # Guardian Metal, as GMET.L
           "BVN": "Silver/Copper"},      # Buenaventura — silver and copper ahead of gold in 2026-Q3; was PGM
    "uk": {"GMET.L": "Tungsten",         # Guardian Metal — Pilot Mountain tungsten; the four were PGM
           "JLP.L": "Copper",            # Jubilee — Zambian copper; sold its chrome and PGM business in 2026-01
           "EEE.L": "Titanium",          # Empire Metals — Pitfield titanium
           "COBR.L": "Rare Earth"},      # Cobra Resources — Boland ionic rare earths
    "id": {"MBMA.JK": "Nickel",          # Merdeka Battery Materials — nickel; was PGM
           "NICL.JK": "Nickel"},         # PAM Mineral — nickel ore; was Tin
}


def new_code(ticker: str, market: str | None) -> str:
    """The code Yahoo knows today: a move from MOVED, else the class or NEX board written with a dash. The hand-made
    list has "GFM.H.V" and "DC.A.TO"; Yahoo answers only to "GFM-H.V" and "DC-A.TO" (2026-12-25: 30 of them had never
    had a price, 9 stood next to the working code)."""
    if ticker in MOVED.get(market or "", {}):
        return MOVED[market or ""][ticker]
    return re.sub(r"^([A-Z0-9]+)\.([A-Z]{1,2})\.(V|TO|CN)$", r"\1-\2.\3", ticker) if market == "ca" else ticker


def apply(rows: list[tuple], market: str | None) -> list[tuple]:
    """rows: (ticker, name, commodity, stage) -> the reviewed list for this market."""
    gone, tags = REMOVE.get(market or "", {}), TAG.get(market or "", {})
    have = {r[0] for r in rows}
    rows = [(new_code(t, market), RENAMED.get(new_code(t, market), n), c, s) for t, n, c, s in rows if t not in gone and (new_code(t, market) == t or new_code(t, market) not in have)]
    have = {r[0] for r in rows}
    out = [r for r in rows if r[0] not in gone] + [r for r in ADD.get(market or "", []) if r[0] not in have]
    relabel = RELABEL_V2.get(market or "", {})
    out = [(t, n, relabel.get(t, c) if c.split("/")[0] == "Diversified" else c, s) for t, n, c, s in out]
    fix = RELABEL_FIX.get(market or "", {})
    out = [(t, n, fix.get(t, c), s) for t, n, c, s in out]
    return [(t, f"{n} · {tags[t]}" if t in tags else n, c, s) for t, n, c, s in out]
