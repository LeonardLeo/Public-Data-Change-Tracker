# Data sources and terms

Attribution: The World Bank: World Development Indicators (WDI): [archived releases](https://datatopics.worldbank.org/world-development-indicators/wdi-archives.html). Original indicator providers are identified in the archived Series worksheet, including its source field. The application extracts a selected scope, normalizes observation keys and values, compares releases and derives statistics; these transformations are produced by this project.

The [dataset terms](https://www.worldbank.org/ext/en/legal/terms-conditions/datasets) describe the default CC BY 4.0 license, additional conditions and exceptions for third-party indicators. Check the indicator-specific metadata and original provider conditions before redistributing data. The repository software license applies to project code, not to external datasets or third-party metadata. Reference workbooks are acquired directly from the publisher using `python -m tracker.bootstrap`. The extracted workbook fingerprints match the verified reference imports. Full raw workbooks are kept locally rather than included in the current source tree. Earlier repository revisions may still contain previously committed files; changing the current tree does not rewrite Git history.

No institutional logo, sponsorship or endorsement is used in the application. Publisher names identify data sources only.

The application distinguishes missing numeric cells from absent observation keys. Regional aggregates may overlap individual economies. Model scores are review priorities within an indicator, not error probabilities. Source notes describe archived documentation and do not by themselves establish the cause of an estimate revision.

## Selected indicator providers

The December 2025 archived Series metadata identifies the following source programmes or providers. This is a concise index; consult the original Series source field for the full attribution and terms.

| Indicator | Source programme or providers |
|---|---|
| EG.ELC.ACCS.ZS | SDG 7.1.1 Electrification Dataset (ESMAP) |
| NY.GDP.PCAP.CD | National statistical organisations and central banks, OECD national accounts, staff estimates |
| SH.DYN.MORT | UN Inter-agency Group for Child Mortality Estimation |
| SH.H2O.BASW.ZS | WHO/UNICEF Joint Monitoring Programme |
| SH.STA.BASS.ZS | WHO/UNICEF Joint Monitoring Programme |
| SH.STA.MMRT | Trends in Maternal Mortality (WHO, UNICEF, UNFPA and World Bank Group) |
| SH.XPD.CHEX.GD.ZS | WHO Global Health Expenditure Database |
| SP.DYN.IMRT.IN | UN Inter-agency Group for Child Mortality Estimation |
| SP.DYN.LE00.IN | UN World Population Prospects, national statistical offices, Eurostat |
| SP.POP.TOTL | UN World Population Prospects, national statistical offices, Eurostat and UN Population and Vital Statistics Report |

Source metadata comparison: [validated archive analysis](https://github.com/LeonardLeo/Public-Data-Change-Tracker/actions/runs/48031226968).
