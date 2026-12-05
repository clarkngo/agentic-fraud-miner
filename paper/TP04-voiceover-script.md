# TP04 Voice-Over Script

Agentic Fraud Mining · DS 520 Data Mining

The same text is in each slide's speaker notes. To record: Slide Show → Record → record the current slide.
Total ≈ 2029 words. The demo slide (16) plays a 3:52 video.


## Slide 1: Agentic Fraud Mining
**Presenter:** Clark Jason Ngo

Hello everyone. I'm Clark Jason Ngo, and together with my teammates Bhargavi Udari, Mrunali Vaidya, and Yashasree Duggiempudi, we're presenting Agentic Fraud Mining for DS 520 Data Mining.

Our project asks a simple question: can we find fraud in financial transactions, and explain why it looks like fraud, without sending sensitive data outside the organization?

## Slide 2: Agenda
**Presenter:** Clark Jason Ngo

Here's our roadmap. I'll start with the problem we're solving, why it matters, and the background. Then Bhargavi will walk through our approach, Mrunali will show how we implemented it, and Yashasree will present our evaluation, results, and discussion. I'll close with our conclusion and future work.

## Slide 3: Problem Statement
**Presenter:** Clark Jason Ngo

Fraud detection is a classic data-mining problem, but it's hard for four reasons.

First, fraud is rare. In our data, it's less than one percent of all transactions.
Second, confirmed fraud labels are scarce, and they often arrive weeks later.
Third, unsupervised anomaly detectors can flag unusual transactions without any labels, but they only give a score. An analyst still has to figure out why it was flagged.
And fourth, large language models are great at explaining, but sending customer transaction data to a cloud API is often not allowed.

So our research question is: can a locally hosted LLM agent turn anomaly alerts into accurate, explainable audit decisions, without the data ever leaving the machine?

## Slide 4: Motivation
**Presenter:** Clark Jason Ngo

Why does this matter?

Fraud teams are flooded with alerts, and most of them turn out to be false alarms. Every alert needs a person to dig through account history.

A detector score alone doesn't help much. It doesn't say what looks wrong.

And because transaction data is so sensitive, many organizations simply can't use cloud AI tools.

So our goal is to give analysts two things: a ranked list of the most suspicious transactions, and a written, evidence-based explanation for each one, produced entirely on local hardware.

## Slide 5: Background & Related Work
**Presenter:** Clark Jason Ngo

Here's where our work fits.

Rule-based systems are easy to audit, but they miss new fraud patterns.
Supervised models like XGBoost are very accurate, but only when you have lots of labeled fraud.
Unsupervised detectors need no labels. Isolation Forest isolates unusual points using random splits, and Local Outlier Factor compares how dense a point's neighborhood is. But both only give a score, with no explanation.
Finally, LLM agents, following ideas like ReAct, can reason and call tools, but they raise privacy and hallucination concerns.

Our project combines these: classical detectors find the alerts, and a local LLM agent explains them.

Now I'll hand it over to Bhargavi to explain our approach.

## Slide 6: Approach: Pipeline Overview
**Presenter:** Bhargavi Udari

Thanks, Clark. Our pipeline has five stages.

We start with a transaction ledger in the PaySim format. PaySim simulates mobile-money transfers.
Next, we compute behavioral features for each transaction.
Then anomaly detectors score every transaction, and the top one percent become alerts.
For each alert, a local LLM agent investigates using a small set of safe data tools.
And finally, it writes a structured audit report that a human analyst reviews.

The key idea is simple: the detector decides what to look at, and the agent explains why.

## Slide 7: Data, Features & Detectors
**Presenter:** Bhargavi Udari

For data, we used a synthetic dataset that follows PaySim's structure: about 27,600 transactions over 30 days, with 0.64 percent fraud. The fraud pattern is realistic: an account is taken over, the money is transferred to a mule account, and then it's cashed out.

We split the data by time. We train on the first 70 percent and test on the last 30 percent, so the models never see the future.

Our features describe behavior, using only past transactions: how much of the balance was drained, how many transactions happened in the last 24 hours, how unusual the amount is for that account, and how many senders pay into the destination account.

We compared two label-free detectors, Isolation Forest and Local Outlier Factor, against a supervised gradient-boosting model. The supervised model shows what labels can buy you.

## Slide 8: Agent Design
**Presenter:** Bhargavi Udari

The agent is the core of our project.

We run the Qwen 2.5 model, with seven billion parameters, locally using Ollama.

The agent can't run arbitrary code. It can only call four read-only tools, such as account history or counterparty flow, and every tool argument is validated. It gets at most four rounds of tool calls per alert.

Then it must write its answer in a fixed JSON format: a verdict of fraud, suspicious, or legitimate, the type of fraud, the evidence it used, and a recommended action.

For privacy, all account IDs are replaced with pseudonyms before the model sees them, and the agent can only see data up to the time of the alert.

Now Mrunali will show how we implemented it.

## Slide 9: Implementation
**Presenter:** Mrunali Manohar Vaidya

Thank you, Bhargavi. We built the system as an open-source Python package with five modules.

The data module generates or loads the transactions.
The features module builds the behavioral features.
The models module trains the detectors and computes the metrics.
The agent module runs the Ollama tool-calling loop and validates every report.
And the pipeline module runs everything end to end and saves all results to one JSON file.

We used pandas, scikit-learn, Pydantic, and Ollama. Every time we push to GitHub, a smoke test runs and our dashboard is redeployed automatically. And the whole project can be rebuilt with a single command.

## Slide 10: Interactive Dashboard
**Presenter:** Mrunali Manohar Vaidya

Here's our interactive dashboard, which is live on GitHub Pages.

The summary shows the key metrics at a glance.
In the alert explorer, you can click any alert and read the agent's full report: its verdict, the evidence it cited, and the tool calls it made. This lets an analyst check the agent's reasoning instead of just trusting it.
And the benchmarks section compares the detectors side by side.

Now Yashasree will present our evaluation and results.

## Slide 11: Evaluation Setup
**Presenter:** Yashasree Duggiempudi

Thank you, Mrunali. We evaluated two research questions.

For RQ1, how well do the detectors rank fraud, our main metric is the area under the precision-recall curve, or PR-AUC. We chose it because when fraud is less than one percent of the data, accuracy, and even ROC-AUC, can look great while missing most of the fraud. We also measured precision, recall, and F1 when analysts can only review the top one percent of transactions.

For RQ2, we gave the agent the top 16 Isolation Forest alerts. A FRAUD verdict counts as a positive, and SUSPICIOUS means the case is escalated to a human. We also measured the time per case and the number of tool calls, and we checked the reports by hand.

## Slide 12: RQ1 Results: Detectors
**Presenter:** Yashasree Duggiempudi

Here are the RQ1 results.

Isolation Forest was clearly the best label-free detector, with a PR-AUC of 0.485. For comparison, random guessing would score under 0.01, because fraud is less than one percent of the test data. And 12 of its top 16 alerts were real fraud.

Local Outlier Factor was close to random at 0.017, and averaging it with Isolation Forest actually made the results worse.

The supervised gradient-boosting model reached 0.957, which shows how valuable labels are when you have them. But when labels are missing or delayed, Isolation Forest is a solid first filter.

## Slide 13: RQ2 Results: Local Agent
**Presenter:** Yashasree Duggiempudi

For RQ2, the agent was precise but cautious.

It labeled 5 alerts as fraud, and all 5 were correct. That's a precision of 100 percent. But that's only 5 of the 12 fraud cases, so recall was 42 percent.

The other 11 alerts, including all 4 legitimate ones, it marked as suspicious and sent to a human. It never cleared an alert on its own.

Every report followed the required format, with zero errors, and the agent used about three tool calls per case. Each investigation took about two minutes on a laptop.

On the right is an example report from our dashboard.

## Slide 14: Discussion & Limitations
**Presenter:** Yashasree Duggiempudi

So what do these results mean?

On the positive side, Isolation Forest works well as a first filter without labels. The agent never wrongly accused a legitimate transaction. And every claim in its reports can be traced back to a tool call, all without any data leaving the machine.

But there are limitations. We used synthetic data, a single run, and only 16 alerts. In our hand review, the agent sometimes contradicted its own evidence. For example, it called merchant accounts "mules", partly because pseudonymization hid the difference between merchants and customers. And two minutes per alert is still slow.

Back to Clark for the conclusion.

## Slide 15: Conclusion & Future Work
**Presenter:** Clark Jason Ngo

Thank you, Yashasree. To conclude:

For RQ1, Isolation Forest was the most effective label-free detector.
For RQ2, the local agent was precise but cautious. It's best used as decision support for analysts, not as a replacement for them.
And we showed that you can get explainable reports with privacy by design: a local model, read-only tools, and structured reports that can be checked.

Next, we'd like to test on the full PaySim dataset with more alerts and repeated runs, automatically check each claim against the tool results, give the agent safe context like account type, and try faster local models.

Before we take questions, here's a short walkthrough of our code and the live app.

## Slide 16: Demo Walkthrough
**Presenter:** Clark Jason Ngo

Video: agentic-fraud-mining-walkthrough.mp4 (3:52). Start talking when the video starts; the [m:ss] cues match the video. If you fall behind, skip ahead to the next cue.

[0:00] Here's a short walkthrough of our code and the live app.

[0:08] The project is one Python package with five modules. The docs folder is our dashboard, and one command rebuilds everything.

[0:17] First, the features. For each transaction, we measure how much of the sender's balance it drains, the sender's activity in the last 24 hours, and how many senders pay into the destination. The amount z-score uses only the account's past, so there's no leakage. Then we split by time: train on the first 70 percent, test on the rest.

[0:41] Next, the detectors. Isolation Forest and Local Outlier Factor need no labels. The gradient-boosting model is our supervised reference: XGBoost when it's available, otherwise scikit-learn's HistGradientBoosting, which is what our run used.

[1:00] This is the agent's toolbox: only four read-only tools, and every argument is validated with Pydantic. Even the group-by is limited to fixed options. The answer must match the AuditReport schema: a verdict, a fraud type, evidence, and an action.

[1:20] Before anything reaches the model, account IDs become keyed pseudonyms. The real IDs never leave our code.

[1:33] Here's the investigation loop. The tools only see data up to the alert, plus a short delay. The model runs locally through Ollama at temperature zero, with up to four rounds of tool calls, all logged. The final answer is schema-constrained JSON, validated again with up to two retries. And the case ID is set by our code, not by the model.

[2:02] Without the LLM, the pipeline runs in about nine seconds and reproduces our benchmark: Isolation Forest at a PR-AUC of 0.485, Local Outlier Factor close to random, and the supervised reference at 0.957.

[2:15] Here's one live audit with Qwen 2.5, sped up from about ninety seconds. The agent called three tools and returned a validated report. But the ground truth says this case is legitimate. The agent read a merchant that receives many payments as a mule account, and escalated it. That's the same weakness we found in our hand review, and it's the reason a human stays in the loop.

[2:42] Finally, the live dashboard.

[2:46] The summary shows the dataset and our headline results.

[2:55] The alert explorer lists the top 16 Isolation Forest alerts with the agent's verdicts.

[3:01] Clicking an alert opens its audit report: the verdict, a plain-English summary, and the evidence it cited.

[3:08] Every claim can be checked against the tool trace, so an analyst can see exactly what the agent looked up.

[3:17] This alert is legitimate. The agent didn't clear it; it marked it suspicious and sent it to a human.

[3:24] The benchmarks compare the detectors with PR-AUC and precision-recall curves.

[3:37] And the review queue compares accepting every alert, our local agent, and the rule-based oracle.

[3:44] Everything is open source on GitHub, and the dashboard is live. Thanks for watching.

## Slide 17: Key References
**Presenter:** Clark Jason Ngo

These are our key references, including the original papers for Isolation Forest, Local Outlier Factor, XGBoost, the PaySim simulator, the precision-recall metric, and ReAct agents. Our code and the live dashboard are on GitHub at the link shown.

## Slide 18: Q&A
**Presenter:** Clark Jason Ngo

Thank you for listening. On behalf of Bhargavi, Mrunali, Yashasree, and myself, we're happy to take any questions.
