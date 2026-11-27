def table(rows=None):
    rows=rows or [('037833100','Example A','COM',10,100,'SH',''),('023135106','Example B','COM',5,50,'SH','')]
    return '<informationTable xmlns="http://www.sec.gov/edgar/document/thirteenf/informationtable">'+''.join(
        f'<infoTable><nameOfIssuer>{name}</nameOfIssuer><titleOfClass>{kind}</titleOfClass><cusip>{cusip}</cusip><value>{value}</value><shrsOrPrnAmt><sshPrnamt>{shares}</sshPrnamt><sshPrnamtType>{units}</sshPrnamtType></shrsOrPrnAmt>{f"<putCall>{option}</putCall>" if option else ""}</infoTable>'
        for cusip,name,kind,shares,value,units,option in rows)+'</informationTable>'

def form4():
    rows=''
    for code,disposition in [('P','A'),('S','D'),('A','A')]:
        rows+=f'<nonDerivativeTransaction><securityTitle><value>Common</value></securityTitle><transactionDate><value>2024-05-01</value></transactionDate><transactionCoding><transactionCode>{code}</transactionCode></transactionCoding><transactionAmounts><transactionShares><value>10</value></transactionShares><transactionPricePerShare><value>12.50</value><footnoteId id="F1"/></transactionPricePerShare><transactionAcquiredDisposedCode><value>{disposition}</value></transactionAcquiredDisposedCode></transactionAmounts></nonDerivativeTransaction>'
    return f'<ownershipDocument><documentType>4</documentType><issuer><issuerCik>123</issuerCik><issuerName>Synthetic Fixture Inc</issuerName><issuerTradingSymbol>TEST</issuerTradingSymbol></issuer><reportingOwner><reportingOwnerId><rptOwnerCik>0000004567</rptOwnerCik><rptOwnerName>Fictional Owner</rptOwnerName></reportingOwnerId></reportingOwner><nonDerivativeTable>{rows}</nonDerivativeTable></ownershipDocument>'

def reference_html(count=7):
    rows=''.join(f'<tr><td>history</td><td>S{i}<span> - Fixture Stock {i}</span></td><td>{20-i}</td><td>{"Add 10%" if i in (3,6) else ""}</td><td>1,000</td><td>$10</td><td>$10,000</td><td></td><td>$999999</td></tr>' for i in range(count))
    return f'<p id="p2">Period: <span>Q3 2024</span><br>Portfolio date: <span>30 Sep 2024</span><br>No. of stocks: <span>{count}</span></p><table id="grid"><tbody>{rows}</tbody></table>'
