"""Word lists shared by the checks."""

# Words that agreements use for the same side of the deal.
ROLES = [
    {"Purchaser", "Buyer", "Investor", "Acquirer", "Acquiror"},
    {"Company", "Issuer", "Corporation"},
    {"Seller", "Vendor"},
]

# Capitalized words that can come before a term without being part of it.
OPENING_WORDS = set(
    "A After All An And Any As At Before Both By Each Either Every For From If In Neither No Nor "
    "Of On Or Such That The This To Unless Until Upon When Where With".split()
)

# Single words that English capitalizes anyway, so a capital does not make them a contract term.
ALWAYS_CAPITALIZED = set(
    "Monday Tuesday Wednesday Thursday Friday Saturday Sunday "
    "January February March April May June July August September October November December "
    "Alabama Alaska Arizona Arkansas California Colorado Connecticut Delaware Florida Georgia Hawaii Idaho "
    "Illinois Indiana Iowa Kansas Kentucky Louisiana Maine Maryland Massachusetts Michigan Minnesota "
    "Mississippi Missouri Montana Nebraska Nevada Ohio Oklahoma Oregon Pennsylvania Tennessee Texas Utah "
    "Vermont Virginia Washington Wisconsin Wyoming Federal American British Canadian European "
    "Ontario Quebec Alberta "
    "State Section Article Exhibit Schedule Annex Appendix Form Rule Regulation Internet".split()
)

# Short names that readers know without a definition.
KNOWN_SHORT_NAMES = set(
    "SEC FINRA NASD NYSE AMEX IRS FDA EMA DEA EPA FTC DOJ PTO USPTO WIPO OFAC CFIUS OSHA DOL HHS NIH CMS FCC "
    "US USA UK EU UN GAAP IFRS PCAOB AICPA FASB ERISA COBRA HIPAA FCPA GDPR CCPA RICO UCC DGCL CFR USC "
    "NVCA AAA JAMS ICC CEO CFO COO CTO IPO IP NDA PDF CUSIP DTC EDGAR LLC LLP LP IT".split()
)
