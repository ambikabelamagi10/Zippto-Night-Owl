# My notes on the cleaning
Date: 25 December 2026

1. Why I changed all the times to IST
   Some time notations were in UTC and some in IST. Night means 12 AM to 4 AM in India, so I changed everything to IST. Otherwise some night orders would be counted as day orders, and some day orders as night.

2. Why I used order_id to remove duplicates
   Every order should have its own unique ID. If the same ID comes twice, it is the same order saved again. Some copies looked different because the city spelling or time format was different, so I matched them by order_id and kept one row for each. This removed 3,702 rows.
