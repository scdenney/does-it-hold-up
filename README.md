# Does It Hold Up?

> **This is a fork.** Alexander Kustov created *Does It Hold Up?* The text following this note is his original README. It is verbatim his, unchanged. I have, however, repurposed his tool for a self-audit of my own. Credit goes to Alexander for the method, for scoring, and indeed for nearly all of the code. I have added three new options. The first is an option for listing individual coauthored papers. The second is an option for auditing papers that rely on sources rather than data (runs on a separate track). The third is a display theme. By default, each of the new options is disabled (unless specified in the input files). The qualitative track option is new (not yet tried on actual papers). These new additions have not been reviewed or endorsed by Alexander. Please read the description of [what the fork is adding](skills/ai-replication-audit/references/fork.md) first. If none of the new options are of interest to you, use [the original tool](https://github.com/alexkustov/does-it-hold-up).
>
> Steven Denney

We all make mistakes. How often, though, do we go back and check whether any of them made it into our published work before someone brings it up? I put together this tool to make it easier for you to do a *good-faith* audit of your own research with the help of AI.

For instance, you can attach a PDF of one of your papers and the appendix to a regular chat and ask the following:

```text
Can you do a good-faith AI audit of this paper for me, following
the audit algorithm here? https://github.com/alexkustov/does-it-hold-up

Let's go over the main claims of the paper together first.
```

Or you can just copy and paste [the audit algorithm](skills/ai-replication-audit/ALGORITHM.md). For the full audit you'll need the data and the code you used in the paper. If you use Codex or Claude Code, ask it to follow the [full skill](skills/ai-replication-audit/SKILL.md) and point it to the folder with your paper and replication files.

I would actually take a couple of minutes to go through the list of claims your AI comes up with. In my case there was quite a bit of back and forth about what exactly it is that I'm claiming in a particular paper. Did I really say that X doesn't affect Y? I thought all I said was that I didn't find any evidence that it did. Well, it turns out you can easily say one thing in the results section and the other in the abstract.

Apart from the usual checking of whether your results are reproducible and robust, I wanted to make sure that you also get to revisit some of these possibly unwarranted extrapolations (what I call "rigor of inference" below). Where a proposed correction involves redoing the analysis, I also have the AI go ahead and do it whenever possible.

So you get to see all of this, side by side, in a private questionnaire after two AI reviewers have gone over your paper independently (with a third one adjudicating disagreements). You can agree, disagree or suggest something else. Importantly, you get the last word on what to correct and what to share.

As a side benefit, you end up with updated replication files and errata for any corrections you make, along with a personal scorecard like the one below. If you have your own website, you can also put the interactive version there ([here's mine](https://alexanderkustov.org/publications/audit/)).

Just to give you an idea of how to read this thing, take Paper 2 in the fictitious example below. All three results are reproducible and robust enough by my lights (a B or above). It's the interpretation of the third one that I would take issue with, hence the half-filled dot.

![Fictional scorecard for A. Researcher. Across four papers, 9 of 12 claims fully replicated, two partially replicated and one did not replicate.](docs/scorecard.png)

[Full audit algorithm](skills/ai-replication-audit/ALGORITHM.md) · [Setup instructions](INSTALL_FOR_AI.md) · [Method credits](NOTICE.md)
