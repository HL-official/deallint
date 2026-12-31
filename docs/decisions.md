# Design decisions

One entry per design choice: what we picked, what we rejected and why.

## 1. Run the model locally

- **Picked:** `qwen3:8b` through Ollama on the laptop.
- **Rejected:** a cloud model API.
- **Why:** deal documents are confidential, and this way they never leave the laptop.

## 2. Call Ollama with plain HTTP requests

- **Picked:** the `requests` library against Ollama's local API.
- **Rejected:** a dedicated client library or an LLM framework.
- **Why:** we only need one simple call, and it stays easy to see exactly what is sent to the model.

## 3. Turn off the model's thinking mode for the setup check

- **Picked:** `"think": false` in `scripts/check_ollama.py`.
- **Rejected:** leaving `qwen3`'s thinking mode on.
- **Why:** a one-word check doesn't need reasoning, which would only make it slower. We will decide separately for extraction in milestone 2.

## 4. Use Word's automatic numbering in the sample SPAs

- **Picked:** real automatic section numbers. DealLint will work them out from the file's numbering settings, and we will compare the results with the numbers Word displays.
- **Rejected:** typing section numbers as plain text, which python-docx can read directly.
- **Why:** many real SPAs use automatic numbering, so a tool that only reads typed numbers would miss them.

## 5. One answer-key entry per error, even if it appears in several places

- **Picked:** one entry that lists every sentence the error appears in.
- **Rejected:** a separate entry for each sentence.
- **Why:** using "Investor" twice is one mistake, so it should count once in the score.

## 6. Build each sample SPA from one clean text, with errors swapped in

- **Picked:** one correct contract text in `scripts/spa_text.py`. Each error is a sentence swap, and `answers.json` is written from the same swaps.
- **Rejected:** writing each SPA and its answer key by hand.
- **Why:** the answer key can't drift from the document, and adding more test SPAs in milestone 4 only means adding more swaps.

## 7. Work out section numbers in Python and test them against Word

- **Picked:** read the numbering settings from the `.docx` file, count the paragraphs, and compare the results with numbers exported from Word.
- **Rejected:** asking Word for the numbers each time DealLint runs.
- **Why:** controlling Word from a script was slow and sometimes got stuck. Reading the file is fast and doesn't need Word to be open.
- **Not handled yet:** lists that restart partway, numbers inside tables, and section numbers typed as plain text.

## 8. Check cross-references with code, not the model

- **Picked:** find references with a text pattern, then look each one up in the list of real section numbers.
- **Rejected:** asking the model whether each reference is valid.
- **Why:** a section either exists or it doesn't, so code gives the same exact answer every time.
- **Not handled yet:** a reference to a section that exists but is the wrong one.

## 9. Find undefined terms by the word in front of them

- **Picked:** treat two or more capitalized words as a contract term when a word such as "a", "any" or "the" comes before them at least once. Report it if no definition in quotes exists.
- **Rejected:** reporting every capitalized phrase that has no definition.
- **Why:** names such as "Lantern Robotics" and "Example Way" are capitalized too, and reporting them would bury the real issues.
- **Not handled yet:** terms that never have such a word in front. Single-word terms were added later (decision 33).

## 10. Use a fixed list of party words

- **Picked:** group words for the same side of the deal, such as Purchaser, Buyer and Investor. Report any the agreement uses but doesn't define, and suggest the defined word from the same group.
- **Rejected:** asking the model which party a word refers to.
- **Why:** agreements use only a few common party words, so a short list is faster, predictable and easy to test.
- **Not handled yet:** party words outside the list, and sentences that name the wrong party with a defined word.

## 11. Do the share math in code, with exact decimals

- **Picked:** read the shares, price and total from a sentence and multiply them with Python's `Decimal`. Allow a difference smaller than the last digit the agreement shows.
- **Rejected:** asking the model to check the math, and using ordinary floating-point numbers.
- **Why:** a model can slip on arithmetic, and floating-point numbers aren't exact. The allowance keeps normal rounding from looking like an error.
- **Not handled yet:** numbers spread over several sentences, and sentences with more than one purchase. Those are skipped, not guessed.

## 12. Report words and figures that disagree, without choosing one

- **Picked:** turn the words into a number, compare it with the figures in brackets, and ask the reader to check which is right.
- **Rejected:** suggesting that the words are right. Courts often prefer the words, but that doesn't show what the parties meant.
- **Why:** the document alone can't settle it, and a confident wrong suggestion is worse than a question.
- **Not handled yet:** fractions such as "one and one-half", and figures that come before the words.

## 13. Let the model find terms, and let code confirm them

- **Picked:** the model returns each term's value and the sentence it copied. Code accepts the value only if a real sentence in the document contains it. If the copied sentence is wrong, code uses another sentence only when exactly one contains the value.
- **Rejected:** trusting the model's answer, or finding every term with text patterns.
- **Why:** agreements word these terms in many ways, which suits a model. But in a trial the model gave the right closing date with the wrong sentence, so its answers need checking.
- **Known problem:** when an agreement states two different prices, the model picks one, and which one changed when the prompt wording changed. In the sample documents, 17 of 18 terms are correct for this reason. The comparison step needs to look at every stated price.
- **Not handled yet:** documents too long for one request, about 28,000 characters. These stop with an error until milestone 5.

## 14. Check every mention of a price or party name

- **Picked:** the model reads the term sheet and the agreement. For prices and party names, code also compares every mention in the agreement with the term sheet.
- **Rejected:** comparing only the model's one answer for each term.
- **Why:** an agreement can contradict itself. SPA 1 states both $1.25 and $1.20, so one answer can hide the error.
- **Improved later:** decision 32 adds the share count and closing date, and skips dividends and related companies. Board seats are still checked in one place only.

## 15. Say so when a term could not be confirmed

- **Picked:** a "please check this yourself" finding for each term the model missed or code couldn't confirm.
- **Rejected:** leaving the term out of the results.
- **Why:** silence would look like the term had been checked and was fine.

## 16. Attach each comment to the exact words, in a copy of the file

- **Picked:** split Word's text runs so the comment covers only the words with the problem, and save the result as a new file in `output/`.
- **Rejected:** commenting on whole paragraphs, and changing the original file.
- **Why:** the reader sees the problem at once, and the original stays untouched. If the exact words can't be found, the comment covers the sentence.
- **Not handled yet:** findings inside tables. Their comment goes on the first text in the document and quotes the sentence.

## 17. Run the checks in a local service

- **Picked:** a small FastAPI service that accepts connections only from this computer. The Word sidebar sends it the document and gets back the findings.
- **Rejected:** rewriting the checks in TypeScript inside the sidebar, or hosting the service online.
- **Why:** the checks stay in one place with their tests, and the document never leaves the laptop.

## 18. Build the sidebar as a small React page served from this computer

- **Picked:** React and TypeScript with Vite, served at `https://localhost:3000`, and a short `manifest.xml` that tells Word where to find it.
- **Rejected:** Microsoft's project generator, and hosting the page online.
- **Why:** the generator adds many files we don't need, and we can explain every file here. Word requires HTTPS, so a certificate trusted only on this computer is created with `npm run certificate`.
- **Limit:** Microsoft requires its Office library to load from its own address, so opening the sidebar needs internet. The checks still run on this computer.

## 19. Return the quick issues first

- **Picked:** two requests. `/check/rules` returns what code finds in under a second, and `/check/terms` returns the term sheet comparison when the model finishes, in about a minute.
- **Rejected:** one request that waits for everything, and one long reply sent in pieces.
- **Why:** the reader can start on real issues at once, and two ordinary requests are simpler to build and test. If the model fails, the quick issues still show.

## 20. Offer a fix only when code knows the exact words to replace

- **Picked:** each finding carries its fix, and quotes that show where the fix comes from. There is no fix when a person has to decide, or when the agreement writes the value another way, such as "two" for 2.
- **Rejected:** asking the model to rewrite the sentence, and guessing a replacement.
- **Why:** a wrong automatic change in a contract is worse than none, and a lawyer wants to see the source before accepting one.
- **Known limit:** a corrected total uses the share count and price in that same sentence. If that price is wrong too, the total must be checked again after the price is fixed.

## 21. Let Word hand over the open agreement

- **Picked:** the sidebar asks Word for a copy of the open document, so unsaved edits are checked too. The reader chooses only the term sheet file.
- **Rejected:** asking the reader to pick the agreement file as well.
- **Why:** a file on disk can be older than what is on screen, and picking it again is an easy place to choose the wrong draft.

## 22. Send checks through the sidebar's own server

- **Picked:** the sidebar's server passes `/check` requests on to the Python service on the same computer.
- **Rejected:** a second certificate for the service, and letting other web pages call it directly.
- **Why:** a page served over HTTPS should not call a plain HTTP address, and this way the service needs no extra setup.

## 23. Say when a check did not finish

- **Picked:** if either check fails, the heading says "Check not finished" and the reason shows under that group.
- **Rejected:** showing the number of issues found so far.
- **Why:** testing with the service turned off showed "0 issues found", which would make an unchecked agreement look clean.

## 24. Find the paragraph first, then the words in it

- **Picked:** match the finding's sentence to a paragraph in Word, using its position to tell identical sentences apart, then select the exact words inside it.
- **Rejected:** searching the whole document for the words, and trusting the paragraph position alone.
- **Why:** "Investor" appears in several sections, so a plain search can land on the wrong one. Positions shift when someone edits the document, and the service leaves out table text while Word counts it. If only one place can't be confirmed, the sidebar says so and selects nothing.

## 25. Test the sidebar's logic with Node's own test runner

- **Picked:** `node --test` for grouping, quotes and finding the words, kept in functions that don't need Word.
- **Rejected:** adding a test framework, or testing only by hand in Word.
- **Why:** these are the parts most likely to go wrong, and this needs no extra packages.

## 26. Make fixes as tracked changes, and only when every place is certain

- **Picked:** turn on Track Changes, replace only the wrong words, then restore Word's setting. All places are found before any is changed. If one is missing, or the words appear twice in the issue's sentence, nothing is changed.
- **Rejected:** editing the text directly, and replacing every match in the sentence.
- **Why:** the lawyer must be able to see and reject each change. A second "Investor" in a sentence may be part of a name, such as "Investor Rights Agreement". If Word won't turn on Track Changes, for example in a protected document, DealLint doesn't edit at all.

## 27. Undo rejects only DealLint's own tracked changes

- **Picked:** look in the issue's paragraphs for DealLint's exact pair, the deleted wrong words and the added fix, and reject only those. If the numbers don't match, reject nothing and say so.
- **Rejected:** Word's general undo, and rejecting every change in the paragraph.
- **Why:** a lawyer may have made other edits since, and theirs must stay. If the change was already rejected in Word, the issue simply opens again.
- **Known limit:** if someone else made exactly the same change in the same paragraph, DealLint can't tell the two apart, so it leaves both.

## 28. Read tracked changes as if they were accepted

- **Picked:** the checks read inserted text, leave out deleted text, and skip deleted sections and table rows when numbering. The document itself is never altered.
- **Rejected:** accepting the changes in the file before checking it, and checking the old wording.
- **Why:** python-docx skips both versions of a tracked change, so a changed price was simply missing. Accepting the changes in the file would wipe out the lawyer's redlines in the commented copy. The new wording is what the parties would sign.
- **Known limits:** if a tracked change joins two paragraphs, they are still read as two. In the commented copy, a comment on a sentence with a pending change covers the paragraph's unchanged text, not the exact words.

## 29. Score DealLint on contracts it wasn't built with

- **Picked:** eight held-out contracts with 21 errors, kept apart from the two samples used while building the checks. The first score is saved before any check is changed, and later scores are reported next to it.
- **Rejected:** scoring only the original samples, or showing only the final score.
- **Why:** once we have seen what was missed and fixed it, the contracts are no longer a fair test. The first score is the honest one.
- **Limits:** the errors were written by someone who knows the checks, and every contract shares one base text and one term sheet. The score shows which errors DealLint catches, not how it copes with other lawyers' drafting.

## 30. Include errors that no check looks for, and a contract with none

- **Picked:** some errors DealLint has no check for, such as a reference to a real but wrong section, and one correct contract with sentences that look a little like errors.
- **Rejected:** planting only the kinds of error DealLint checks for.
- **Why:** a test it can't fail says nothing. A clean contract shows how often it would waste a lawyer's time.

## 31. Count an error once, and only if every place is found

- **Picked:** an error counts as found only when the type, section and sentence match in every place it appears. Any other finding is a false alarm.
- **Rejected:** giving part of a point, or accepting a finding that is only close.
- **Why:** fixing one of two places still leaves the contract wrong, and a strict rule leaves nothing to argue about.

## 32. Check every mention of the share count and closing date too

- **Picked:** code finds the share count where "Shares" is defined and where the Shares are priced, and every date the Closing has to meet. It uses the words just before an amount or name to skip dividends, exercise prices and related companies.
- **Rejected:** a better prompt, and comparing every number and date in the agreement.
- **Why:** the first score missed contradictions that the model's single answer had hidden. Comparing everything would flag unrelated numbers, such as shares already outstanding.
- **Not handled yet:** other wordings, such as "agrees to purchase 10,000,000 shares", and other amounts per share, such as a conversion price. Board seats are still checked in one place only.

## 33. Report single-word terms only with strong clues

- **Picked:** report a single capitalized word that isn't defined only after a word such as "any" or "each", and never for days, months, states or words such as "Section".
- **Rejected:** treating single words like longer terms, which also count after "the".
- **Why:** "the State" is everywhere in contracts, and one capital letter is weak evidence. This misses some terms, but keeps false alarms down.

## 34. Leave out errors that need an understanding of the deal

- **Picked:** list two misses as known limits: a reference to a real but wrong section, and a sentence with the parties swapped.
- **Rejected:** adding a rule that catches only these two planted sentences.
- **Why:** that would raise the score without making the tool better. A real solution would have the model judge meaning, with its own test.

## 35. Test on real agreements, and break them on purpose

- **Picked:** run the checks on published agreements (two templates and four signed deals, from law firms and SEC filings) and count false alarms. Then delete definitions and break references in the same files, and count what is still caught. Four other agreements stay unread for the final test.
- **Rejected:** counting false alarms alone.
- **Why:** a check can become quiet by becoming blind. This showed that two new rules hid real terms, such as "Balance Sheet Date", and both were tightened.
- **Result:** on the five agreements with section numbers, all 133 broken references were caught, and 36 of 59 deleted definitions. Most of the other terms are single words or short forms, such as "Closing" or "FDA".
- **Limit:** the agreements themselves aren't in this repository, because they belong to others.

## 36. Recognize names that need no definition

- **Picked:** skip laws and public bodies by the kind of word in their name, such as Act or Commission. Also skip job titles, headings, the agreement's own name, and documents it attaches or explains in place.
- **Rejected:** a long list of every law and agency.
- **Why:** real agreements mention dozens of laws, and most false alarms came from them. A list would never be complete.
- **Known limits:** a term that ends in a word like "Code" or "Act" is never reported, and neither is one used without a word such as "the" or "any" in front.

## 37. Read section numbers that are typed as text

- **Picked:** read "4.2" or "(c)" at the start of a paragraph, and accept it only if it fits the order so far. Lists that restart, tables of contents and "ARTICLE IV" with "Section 4.2" also work.
- **Rejected:** treating every number at the start of a paragraph as a section.
- **Why:** addresses and amounts can start a line too. "(i)" is a letter after "(h)" and a roman number after "(a)", so only the order can tell.

## 38. One check that cannot run doesn't stop the others

- **Picked:** show a note that names the check that couldn't run, next to the results of the others.
- **Rejected:** stopping the whole check, which happened before with agreements that have no section numbers.
- **Why:** the other results are still useful, and the note keeps the gap visible.

## 39. Check the agreement, not its exhibits

- **Picked:** stop at the first exhibit after the signature page.
- **Rejected:** reading the whole file as one agreement.
- **Why:** exhibits are separate contracts with their own sections and definitions. One signed filing had 436,000 characters, and only 92,000 were the purchase agreement.
- **Exception:** the list of purchasers is read for deal terms (decision 42).

## 40. Read long agreements in parts, then compare the answers

- **Picked:** split the agreement between paragraphs, ask the same question of each part, then ask once more with only the paragraphs that held an answer.
- **Rejected:** letting code choose which passages the model sees, and taking the first answer.
- **Why:** code can overlook a passage worded in a way we didn't expect, and accuracy matters more here than speed. Different parts can give different answers, and the model can only compare them side by side. If it still can't choose, DealLint asks the reader to check.
- **Cost:** about 40 to 50 seconds per 25,000 characters. The service remembers the answer for each part while it runs, so parts that didn't change aren't read again.

## 41. Check that a value is about the right thing

- **Picked:** code rejects a price that isn't per share, a share count from a sentence about authorized or outstanding shares, a board size given as the investor's seats, and labels such as "the Company" given as a name.
- **Rejected:** trusting any value that appears in the agreement.
- **Why:** in signed agreements the model gave real numbers with the wrong meaning, such as the total price for the price per share.
- **Known limit:** a price written without "per share" near it is reported as not confirmed.

## 42. Read the schedule of purchasers

- **Picked:** include the exhibit headed "Schedule of Purchasers" or "Schedule of Investors" when looking for deal terms, and no other exhibit.
- **Rejected:** leaving out every exhibit.
- **Why:** agreements often say "the number of shares set forth opposite the Purchaser's name on Exhibit A", so the number is only there.
- **Several share counts:** if the schedule lists more than one, code adds them up, and uses the total only if it matches the price per share and the largest dollar amount in the schedule. Otherwise DealLint asks the reader to check.
- **Other exhibits:** DealLint says that they weren't checked.

## 43. Say why a term has no value

- **Picked:** separate messages for a blank, a closing that depends on conditions, a term that wasn't found and an answer that couldn't be confirmed. A blank or condition takes the reader to its place in the agreement.
- **Rejected:** one "please check this yourself" for everything, and saying that a term "is not in this agreement".
- **Why:** each case needs a different next step. The model can also miss a term, so DealLint only says that it wasn't found.
- **Terms missing from the term sheet:** they are one note under the list, not issues, because there is nothing to compare.

## 44. Use the agreement's own date when it closes on signing

- **Picked:** if the closing is "on the date of this Agreement", use the date in the opening paragraph, and say so in the message.
- **Rejected:** asking the reader to look it up.
- **Why:** many deals sign and close on the same day, and the date is already in the agreement.

## 45. Compare one investor in a round with several

- **Picked:** the term sheet's investor has to be one of those listed. Its number of shares can match that investor's row or the whole round.
- **Rejected:** comparing with the one investor the model names, and guessing which number the term sheet means.
- **Why:** a term sheet can describe one investor's part or the whole round. When neither number matches, the message gives both, and there is no one-click fix for numbers in the schedule.
- **Limit:** if the term sheet means one investor's shares but gives the round's total by mistake, DealLint doesn't notice.

## 46. Check every share count that is being bought

- **Picked:** check each number of shares that follows words such as "purchase", "sell" or "issue", as well as those defined as "Shares" or followed by a price.
- **Rejected:** checking every number of shares in the agreement.
- **Why:** a signed agreement stated the share count in two places, and DealLint only checked one. Most other counts are about something else, so code skips authorized, reserved and outstanding shares, options, conversions, and common stock in a preferred stock deal.
- **Known limit:** a repeated count without any of these words nearby is still missed.

## 47. Score the deal terms, not the whole agreement

- **Picked:** "4 of 6 deal terms match", counting only the terms that the term sheet gives. A term matches only if nothing was reported about it, so a blank or unconfirmed term doesn't count.
- **Rejected:** a percentage, and a score that mixes in drafting issues.
- **Why:** a reader can check "4 of 6" against the list of terms. A percentage for the whole agreement would look more exact than it is.
- **Corrections:** a term counts as a match once all its issues have been changed, and Undo reverses it. Skipping an issue doesn't raise the score.

## 48. Warn when the term sheet is for another deal

- **Picked:** show a warning in place of the issue list when the company names differ and fewer than half of the terms match. The reader can still review the issues.
- **Rejected:** warning about any different company name, and listing the differences between two unrelated deals.
- **Why:** a misspelled company name is a real issue to correct, so the name alone isn't enough. Two unrelated deals can also share a value by chance: a real agreement and our sample term sheet both have 10,000,000 shares.

## 49. Test on real agreements that DealLint has not seen

- **Picked:** three signed agreements, with the answers committed before the only run, and the results saved with every miss.
- **Rejected:** reporting only the score on the contracts we wrote, and fixing problems before saving the first result.
- **Why:** we built DealLint while looking at the other contracts, so their score is too kind. The first result on new ones is the fair number.
- **Limits:** three agreements are few, and the term sheets were written from the signed terms, because real ones are rarely published.

## 50. Fix general problems, then test on new agreements

- **Picked:** fix the four problems from the first test that other agreements would have too, then test once on six startup rounds that DealLint had not seen. Both results are reported.
- **Rejected:** reporting the first three agreements again as the new score, and replacing the first result.
- **Why:** a fix always looks good on the agreement it was made for. Only new agreements show whether it helps.
- **What we fixed:** "SECTION 1" on its own line is a section, a par value is not a price, a name can start with a number, and code adds up the investor table when the model can't choose a number.
- **What the test showed:** no false alarms about sections any more, but "Subsection 2.8" is not checked, and a share count or price in an example can be taken for the deal's.
- **Limits:** a random draw chose which references and definitions to break, but Claude wrote the term sheets and judged the results.

## 51. Check references to the agreement's own disclosure schedule

- **Picked:** "Subsection 2.8" is checked like "Section 2.8". For "Section 2.8(c) of the Disclosure Schedule", only 2.8 has to exist in the agreement.
- **Rejected:** treating the schedule as another document, and checking its letters too.
- **Why:** these schedules use the agreement's section numbers, but can have paragraphs of their own under each one.
- **Limit:** a wrong letter in such a reference isn't noticed.

## 52. Skip numbers in examples

- **Picked:** a sentence with "for example" or "by way of illustration" gives no price or share count. A conversion rate is not a price, and the "1" in "Series A-1 Shares" is not a number of shares.
- **Rejected:** asking the model which numbers are examples.
- **Why:** agreements say so in the same few ways, and a rule gives the same answer every time.

## 53. Fewer false alarms about undefined terms

- **Picked:** skip well-known names ("General Public License"), the names of attached exhibits, terms "as defined therein", and names cut off at "and".
- **Rejected:** asking the model whether each term needs a definition, and showing fewer issues without a reason.
- **Why:** about half of the drafting issues in six startup agreements were wrong, and all of those came from this one check. A rule is easy to explain and test, and every missing definition that was caught before is still caught.
- **Limits:** the list of well-known names is never complete, and a law firm's name still looks like an undefined term. A missing definition isn't reported if an exhibit has the same name.

## 54. One file to start everything

- **Picked:** `start.command`, which works as a double-click in Finder and as a terminal command. It starts what isn't running yet, opens Word, and at the end stops only what it started.
- **Rejected:** a separate Mac app, Docker, and running the setup automatically.
- **Why:** a `.command` file needs nothing extra on a Mac. An Ollama that was already running may be in use by something else, so it's left alone. Installing certificates and packages is something the user should choose to do.

## 55. Show the current result, and keep the first runs

- **Picked:** the README says what the current version catches on all 14 real agreements (69 of 83), and that DealLint was improved on them. The first run of each round stays in `docs/scores/`: 13 of 18, 24 of 35 and 20 of 30.
- **Rejected:** calling these agreements unseen, and leading with the first runs of older versions.
- **Why:** readers want to know what DealLint does now. Saying how the number came about keeps it true.
- **Limit:** on new agreements, the result will probably be lower.

## 56. Find undefined terms in more places

- **Picked:** also look after "Purchaser's", at plurals used twice ("Hazardous Materials"), and at short names ("the DPA"). Defined terms are read to their end, and the signature page is skipped.
- **Rejected:** reporting every capitalized phrase, and asking the model.
- **Why:** the third test missed all five removed definitions. The check only looked after words such as "a", "the" and "any".
- **Result:** four of those five are found, and false alarms on the same agreements went from 41 to 1.

## 57. Page numbers are not sections

- **Picked:** if an agreement writes titles next to its section numbers ("2. Closing"), a number alone on a line is skipped.
- **Rejected:** looking at the position on the page, which a Word file made from a web page doesn't have.
- **Why:** page numbers in one agreement were read as sections, which caused 8 false alarms.

## 58. Several prices, and shares sold in parts

- **Picked:** if a sentence prices several series and one price is right, the others are not errors. Share counts that add up to the term sheet's number count as a match.
- **Rejected:** always comparing every number with the term sheet.
- **Why:** both are normal in startup rounds, and DealLint reported correct terms as wrong.
- **Limit:** if a wrong price stands next to the right one for another series, DealLint doesn't notice.
