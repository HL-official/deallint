"""Wording of the sample SPA, and the errors planted in each version.

CLEAN holds the correct sentences that an error can replace. The contract text
refers to them as {name}. Each planted error lists its "swaps" (name -> wrong
sentence, or "" to delete it). "found_in" names the sentences where the error
shows up, if they are not the swapped ones.
"""

CLEAN = {
    "price": '"Purchase Price" means $1.20 per Share.',
    "mae_definition": (
        '"Material Adverse Effect" means any event or change that is materially adverse to the business, '
        "assets or financial condition of the Company, other than changes in general economic conditions."
    ),
    "closing": (
        'The purchase and sale of the Shares (the "Closing") shall take place remotely, by electronic exchange of '
        "documents and signatures, on a Business Day agreed by the Company and the Purchaser that is on or before "
        'March 31, 2027 (the "Outside Date").'
    ),
    "total": (
        "At the Closing, the Purchaser shall pay the Company for 10,000,000 Shares at $1.20 per Share, for a total of "
        '$12,000,000 (the "Aggregate Purchase Price").'
    ),
    "mae_litigation": (
        "No such proceeding, if decided against the Company, would reasonably be expected to have a Material Adverse Effect."
    ),
    "mae_changes": "Since the Balance Sheet Date, there has not been any Material Adverse Effect.",
    "purchaser_information": (
        "The Purchaser has had an opportunity to ask questions of the Company's officers and to review the information "
        "it considers necessary to decide whether to purchase the Shares."
    ),
    "purchaser_confidentiality": (
        "The Purchaser shall keep all Confidential Information confidential and shall use it only to monitor its "
        "investment in the Company."
    ),
    "legend_reference": (
        "Each certificate or book entry for the Shares may carry a legend describing the transfer restrictions in Section 4.5."
    ),
    "board_seat": (
        "With effect from the Closing, the Company shall cause one individual designated by the Purchaser to be elected "
        "to the Board."
    ),
    "cure_period": (
        "by either party, if the other party materially breaches this Agreement and does not cure the breach within "
        "thirty (30) days after receiving written notice of it."
    ),
    "purchaser_notices": (
        "Notices to the Purchaser must be sent to Northfield Ventures Fund I, L.P., 200 Sample Street, Wilmington, "
        "Delaware, notices@northfield.example."
    ),
    "parties": (
        'This Series A Preferred Stock Purchase Agreement (this "Agreement") is dated as of March 1, 2027, '
        'and is between Lantern Robotics, Inc., a Delaware corporation (the "Company"), and Northfield '
        'Ventures Fund I, L.P., a Delaware limited partnership (the "Purchaser").'
    ),
    "confidential_definition": (
        '"Confidential Information" means all non-public information about the Company that the Company gives'
        " to the Purchaser, other than information that becomes public through no fault of the Purchaser."
    ),
    "lien_definition": (
        '"Lien" means any mortgage, pledge, security interest or other encumbrance.'
    ),
    "shares_definition": (
        '"Shares" means the 10,000,000 shares of Series A Preferred Stock to be issued and sold under this '
        'Agreement, and "Share" means any one of them.'
    ),
    "price_delivery": (
        "the Purchaser shall deliver to the Company the Aggregate Purchase Price."
    ),
    "valid_issuance": (
        "When issued and paid for under this Agreement, the Shares will be validly issued, fully paid and "
        "nonassessable, and free of any Lien other than transfer restrictions under this Agreement and "
        "applicable securities Laws."
    ),
    "no_conflict": (
        "The signing and performance of this Agreement by the Company do not violate the Certificate of "
        "Incorporation or the Company's bylaws, breach any material contract to which the Company is a party,"
        " violate any Law that applies to the Company, or create a Lien on any of its assets."
    ),
    "accredited": (
        "The Purchaser is an accredited investor, as that term is defined in Rule 501(a) under the Securities"
        " Act."
    ),
    "transfer_limits": (
        "The Purchaser shall not transfer the Shares unless the transfer is registered under the Securities "
        "Act or exempt from registration, except that the Purchaser may transfer Shares to an Affiliate that "
        "agrees in writing to be bound by this Agreement."
    ),
    "deliveries_reference": (
        "the Company has made the deliveries described in Section 2.4."
    ),
    "board_rights_end": (
        "These rights end when the Purchaser and its Affiliates together hold less than twenty-five percent "
        "(25%) of the Shares."
    ),
    "financial_reports": (
        "For as long as the Purchaser holds any Shares, the Company shall deliver to the Purchaser unaudited "
        "quarterly financial statements within forty-five (45) days after the end of each fiscal quarter, and"
        " annual financial statements within one hundred twenty (120) days after the end of each fiscal year."
    ),
    "confidentiality_exceptions": (
        "The Purchaser may disclose Confidential Information to its partners, advisers and Affiliates who "
        "need to know it and who are bound to keep it confidential, and as required by Law."
    ),
    "conduct": (
        "From the date of this Agreement until the Closing or the termination of this Agreement under Section"
        " 7.1, the Company shall carry on its business in the ordinary course and shall not, without the "
        "written consent of the Purchaser, issue any stock other than under its equity incentive plan, amend "
        "the Certificate of Incorporation or pay any dividend."
    ),
    "legend_removal": (
        "The Company shall remove the legend at the Purchaser's request once the Shares may be sold without "
        "restriction under the Securities Act."
    ),
    "outside_date_termination": (
        "by either party, by written notice to the other, if the Closing has not occurred by the Outside "
        "Date, unless that party's breach of this Agreement caused the delay; or"
    ),
    "termination_effect": (
        "If this Agreement is terminated under Section 7.1, neither party has any further obligation under "
        "it, except that Section 6.3 and Section 8 remain in effect and neither party is released from "
        "liability for a breach that occurred before the termination."
    ),
    "survival": (
        "The representations and warranties in Section 3 and Section 4 survive the Closing for eighteen (18) "
        "months."
    ),
    "company_notices": (
        "Notices to the Company must be sent to Lantern Robotics, Inc., 100 Example Way, Wilmington, "
        "Delaware, legal@lantern.example."
    ),
    "amendment": (
        "This Agreement may be amended, and any of its terms waived, only in a writing signed by the Company "
        "and the Purchaser."
    ),
    "assignment": (
        "Neither party may assign this Agreement without the written consent of the other party, except that "
        "the Purchaser may assign its rights to an Affiliate that receives Shares in accordance with Section "
        "4.5."
    ),
}

SPA_1_ERRORS = [
    {
        "type": "price_mismatch",
        "expected": "$1.20 per share (term sheet)",
        "found": "$1.25 per Share",
        "swaps": {"price": '"Purchase Price" means $1.25 per Share.'},
    },
    {
        "type": "closing_date_mismatch",
        "expected": "On or before March 31, 2027 (term sheet)",
        "found": "On or before April 30, 2027",
        "swaps": {"closing": CLEAN["closing"].replace("March 31, 2027", "April 30, 2027")},
    },
    {
        "type": "total_math_error",
        "expected": "$12,000,000 (10,000,000 x $1.20)",
        "found": "$11,000,000",
        "swaps": {"total": CLEAN["total"].replace("$12,000,000", "$11,000,000")},
    },
    {
        "type": "undefined_term",
        "expected": 'A definition of "Material Adverse Effect"',
        "found": "Used but never defined",
        "swaps": {"mae_definition": ""},
        "found_in": ["mae_litigation", "mae_changes"],
    },
    {
        "type": "inconsistent_party_term",
        "expected": "Purchaser",
        "found": "Investor",
        "swaps": {
            "purchaser_information": CLEAN["purchaser_information"].replace("The Purchaser", "The Investor"),
            "purchaser_confidentiality": CLEAN["purchaser_confidentiality"].replace("The Purchaser", "The Investor"),
        },
    },
    {
        "type": "broken_cross_reference",
        "expected": "Section 4.5",
        "found": "Section 4.7, which does not exist",
        "swaps": {"legend_reference": CLEAN["legend_reference"].replace("4.5", "4.7")},
    },
]

SPA_2_ERRORS = [
    {
        "type": "board_seat_mismatch",
        "expected": "One board seat (term sheet)",
        "found": "Two individuals",
        "swaps": {"board_seat": CLEAN["board_seat"].replace("one individual", "two individuals")},
    },
    {
        "type": "number_words_mismatch",
        "expected": "Words and figures that agree, such as thirty (30)",
        "found": "thirty (45)",
        "swaps": {"cure_period": CLEAN["cure_period"].replace("(30)", "(45)")},
    },
    {
        "type": "party_name_mismatch",
        "expected": "Northfield Ventures Fund I, L.P.",
        "found": "Northfield Ventures Fund II, L.P.",
        "swaps": {"purchaser_notices": CLEAN["purchaser_notices"].replace("Fund I,", "Fund II,")},
    },
]

INTRO = [
    "{parties}",
    "The Company designs and sells mobile robots for use in warehouses. The Company wishes to raise capital by issuing "
    "shares of its preferred stock, and the Purchaser wishes to buy those shares on the terms of this Agreement.",
    "The Company and the Purchaser therefore agree as follows:",
]

DEFINITIONS = [
    '"Affiliate" means, for any Person, any other Person that directly or indirectly controls, is controlled by, or is '
    "under common control with that Person.",
    '"Balance Sheet Date" means December 31, 2026.',
    '"Board" means the board of directors of the Company.',
    '"Business Day" means any day other than a Saturday, a Sunday or a day on which banks in Wilmington, Delaware are '
    "authorized or required to close.",
    '"Certificate of Incorporation" means the Company\'s amended and restated certificate of incorporation, as in effect '
    "at the Closing.",
    '"Common Stock" means the common stock of the Company, par value $0.0001 per share.',
    "{confidential_definition}",
    '"Financial Statements" means the Company\'s unaudited balance sheet as of the Balance Sheet Date and its unaudited '
    "statements of income and cash flows for the year then ended.",
    '"Governmental Authority" means any federal, state, local or foreign government, court, agency or regulator.',
    '"Intellectual Property" means patents, trademarks, copyrights, trade secrets, software, and all applications and '
    "registrations for any of them.",
    '"Knowledge" means the actual knowledge of the Company\'s executive officers after reasonable inquiry.',
    '"Law" means any statute, rule, regulation, order or decree of a Governmental Authority.',
    "{lien_definition}",
    "{mae_definition}",
    '"Person" means any individual, corporation, partnership, limited liability company, trust or other entity.',
    "{price}",
    '"Securities Act" means the Securities Act of 1933, as amended, and the rules issued under it.',
    '"Series A Preferred Stock" means the Series A preferred stock of the Company, par value $0.0001 per share.',
    "{shares_definition}",
]

# Each section is (title, clauses). Each clause is (caption, text, subclauses).
# DEFINITIONS go straight after the first clause of the first section.
SECTIONS = [
    ("DEFINITIONS", [
        ("Defined Terms", "In this Agreement, the following terms have the meanings given below.", []),
        ("Interpretation",
         "Headings are for convenience only and do not affect the meaning of this Agreement. The word including means "
         "including without limitation. References to sections are to sections of this Agreement, and references to "
         "dollars are to the lawful currency of the United States.", []),
    ]),
    ("PURCHASE AND SALE", [
        ("Sale of Shares",
         "On the terms and subject to the conditions of this Agreement, at the Closing the Company shall issue and sell "
         "the Shares to the Purchaser, and the Purchaser shall purchase the Shares from the Company, at the Purchase Price.", []),
        ("Payment",
         "{total} The Purchaser shall pay the Aggregate Purchase Price in cash, by wire transfer of immediately available "
         "funds to the account that the Company designates in writing at least two Business Days before the Closing.", []),
        ("Closing",
         '{closing} The date on which the Closing occurs is called the "Closing Date" in this Agreement.', []),
        ("Closing Deliveries", "At the Closing:", [
            "the Company shall deliver to the Purchaser evidence that the Shares have been issued in the Purchaser's name "
            "in book-entry form;",
            "the Company shall deliver to the Purchaser a certificate of its secretary attaching the Certificate of "
            "Incorporation, the Company's bylaws and the Board resolutions approving this Agreement; and",
            "{price_delivery}",
        ]),
        ("Use of Proceeds",
         "The Company shall use the proceeds from the sale of the Shares for product development, hiring, working capital "
         "and other general corporate purposes. The Company shall not use the proceeds to repurchase its own stock or to "
         "repay loans from its officers, directors or stockholders.", []),
    ]),
    ("REPRESENTATIONS AND WARRANTIES OF THE COMPANY", [
        ("Organization",
         "The Company is a corporation duly organized, validly existing and in good standing under the Laws of the State "
         "of Delaware. The Company has all corporate power needed to own its assets and to carry on its business as now "
         "conducted.", []),
        ("Capitalization",
         "Immediately before the Closing, the authorized capital stock of the Company consists of 50,000,000 shares of "
         "Common Stock, of which 30,000,000 shares are issued and outstanding, and 10,000,000 shares of preferred stock, "
         "all of which are designated Series A Preferred Stock and none of which are issued and outstanding. The Company "
         "has reserved 5,000,000 shares of Common Stock for issuance under its equity incentive plan and 10,000,000 "
         "shares of Common Stock for issuance on conversion of the Shares. Except for those reserved shares, there are no "
         "outstanding options, warrants or other rights to acquire stock of the Company.", []),
        ("Authorization",
         "The Company has taken all corporate action needed to authorize the signing and performance of this Agreement and "
         "the issuance of the Shares. This Agreement is a valid and binding obligation of the Company, enforceable against "
         "it in accordance with its terms, except as limited by bankruptcy, insolvency and similar Laws affecting "
         "creditors generally and by general principles of equity.", []),
        ("Valid Issuance",
         "{valid_issuance} The "
         "Common Stock issuable on conversion of the Shares has been duly reserved and, when issued in accordance with the "
         "Certificate of Incorporation, will be validly issued, fully paid and nonassessable.", []),
        ("No Conflict",
         "{no_conflict} No consent of any Governmental Authority is needed for "
         "the Company to issue the Shares, other than notice filings under applicable securities Laws.", []),
        ("Litigation",
         "There is no claim, action or investigation pending before any Governmental Authority or, to the Company's "
         "Knowledge, threatened against the Company, except for routine proceedings disclosed to the Purchaser in writing. "
         "{mae_litigation}", []),
        ("Intellectual Property",
         "The Company owns, or has a valid right to use, all Intellectual Property needed to carry on its business as now "
         "conducted. To the Company's Knowledge, the Company's products do not infringe the Intellectual Property of any "
         "other Person. Each current and former employee and contractor who helped develop the Company's products has "
         "assigned the resulting Intellectual Property to the Company in writing.", []),
        ("Financial Statements",
         "The Company has delivered the Financial Statements to the Purchaser. The Financial Statements fairly present, in "
         "all material respects, the financial condition and results of the Company as of the date and for the period they "
         "cover, except that they do not contain all of the footnotes required by generally accepted accounting "
         "principles. The Company has no material liabilities other than those shown in the Financial Statements and those "
         "incurred in the ordinary course of business after the Balance Sheet Date.", []),
        ("Absence of Changes",
         "{mae_changes} During that period the Company has carried on its business in the ordinary course and has not paid "
         "any dividend, sold any material asset outside the ordinary course, or made any loan to an officer or director.", []),
        ("Taxes",
         "The Company has filed all tax returns that it was required to file and has paid all taxes shown as due on them. "
         "No tax audit of the Company is in progress, and the Company has not received written notice that one is planned.", []),
    ]),
    ("REPRESENTATIONS AND WARRANTIES OF THE PURCHASER", [
        ("Organization and Authority",
         "The Purchaser is a limited partnership duly formed, validly existing and in good standing under the Laws of the "
         "State of Delaware. The Purchaser has taken all action needed to authorize the signing and performance of this "
         "Agreement, which is a valid and binding obligation of the Purchaser.", []),
        ("Purchase for Own Account",
         "The Purchaser is acquiring the Shares for its own account, for investment, and not with a view to distributing "
         "them in violation of the Securities Act. The Purchaser has no present agreement to sell or transfer the Shares "
         "to any other Person.", []),
        ("Access to Information",
         "{purchaser_information} Nothing in this Section 4.3 limits the representations of the Company in Section 3 or "
         "the right of the Purchaser to rely on them.", []),
        ("Accredited Status",
         "{accredited} The "
         "Purchaser is able to bear the economic risk of its investment, including a complete loss.", []),
        ("Restricted Securities",
         "The Purchaser understands that the Shares have not been registered under the Securities Act. {transfer_limits}", []),
        ("Available Funds",
         "The Purchaser has, and will have at the Closing, enough cash or callable capital commitments to pay the "
         "Aggregate Purchase Price.", []),
    ]),
    ("CONDITIONS TO CLOSING", [
        ("Conditions of the Purchaser",
         "The obligation of the Purchaser to purchase the Shares at the Closing is subject to each of the following "
         "conditions, any of which the Purchaser may waive in writing:", [
            "the representations and warranties of the Company in Section 3 are true and correct in all material respects "
            "as of the Closing Date;",
            "the Company has performed in all material respects the obligations it must perform at or before the Closing;",
            "the Certificate of Incorporation has been filed with the Secretary of State of the State of Delaware and is "
            "in effect;",
            "the Board has taken the action needed to comply with Section 6.1; and",
            "{deliveries_reference}",
        ]),
        ("Conditions of the Company",
         "The obligation of the Company to issue and sell the Shares at the Closing is subject to each of the following "
         "conditions, any of which the Company may waive in writing:", [
            "the representations and warranties of the Purchaser in Section 4 are true and correct in all material "
            "respects as of the Closing Date; and",
            "the Purchaser has paid the Aggregate Purchase Price in accordance with Section 2.2.",
        ]),
    ]),
    ("COVENANTS", [
        ("Board Representation",
         "{board_seat} The Purchaser may remove or replace any such individual at any time by written notice to the Company. "
         "{board_rights_end}", []),
        ("Information Rights",
         "{financial_reports}", []),
        ("Confidentiality",
         "{purchaser_confidentiality} {confidentiality_exceptions}", []),
        ("Conduct Before Closing",
         "{conduct}", []),
        ("Legends",
         "{legend_reference} {legend_removal}", []),
    ]),
    ("TERMINATION", [
        ("Right to Terminate", "This Agreement may be terminated before the Closing:", [
            "by written agreement of the Company and the Purchaser;",
            "{outside_date_termination}",
            "{cure_period}",
        ]),
        ("Effect of Termination",
         "{termination_effect}", []),
    ]),
    ("GENERAL PROVISIONS", [
        ("Survival",
         "{survival} The "
         "covenants that by their terms apply after the Closing survive until they are fully performed.", []),
        ("Notices",
         "All notices under this Agreement must be in writing and are effective when delivered by hand, by courier or by "
         "email with confirmation of receipt. {company_notices} {purchaser_notices} A party may change its "
         "address by notice to the other party.", []),
        ("Governing Law",
         "This Agreement is governed by the Laws of the State of Delaware, without regard to its conflict of laws rules. "
         "Each party submits to the exclusive jurisdiction of the state and federal courts located in Delaware for any "
         "dispute about this Agreement.", []),
        ("Expenses",
         "Each party shall pay its own legal fees and other expenses relating to this Agreement.", []),
        ("Amendment and Waiver",
         "{amendment} A delay in exercising a right is not a waiver of that right.", []),
        ("Assignment",
         "{assignment}", []),
        ("Entire Agreement",
         "This Agreement is the entire agreement between the parties about its subject matter and replaces all earlier "
         "discussions, term sheets and understandings.", []),
        ("Counterparts",
         "This Agreement may be signed in counterparts and by electronic signature. Each counterpart is an original, and "
         "all of them together are one agreement.", []),
    ]),
]

CLOSING_LINE = "The parties have signed this Agreement as of the date stated in its first paragraph."

SIGNATURES = [
    ("COMPANY", "LANTERN ROBOTICS, INC."),
    ("PURCHASER", "NORTHFIELD VENTURES FUND I, L.P."),
]
