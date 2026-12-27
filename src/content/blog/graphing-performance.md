---
title: Graphing performance
description: I've been getting into data analysis and training performance is a perfect
  target for such analysis. Using pandas, along with matplotlib, NumPy and SciPy,
  I ...
pubDate: '2012-04-25T08:49:45Z'
updatedDate: '2012-04-25T09:01:13Z'
---

I've been getting into data analysis and training performance is a perfect target for such analysis.

Using [pandas](http://pandas.pydata.org), along with [matplotlib](http://matplotlib.sourceforge.net), NumPy and SciPy, I can graph the number of hours run

![](/images/training2.png)

The python I used for this is

<script src="https://gist.github.com/2488202.js?file=training.py"></script>

(Note that I had to use ImageMagick's convert -trim +repage to remove unnecessary white space for display here - I'm sure I could have fiddled more withpyplot for a while to achieve similar results)

The data comes from my [training summary](/trainingsummary), a drupal view I created to produce a CSV of my training log for such purposes (importing it into excel and playing it with it there was my original analysis method)
