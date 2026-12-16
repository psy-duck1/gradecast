# Walkthrough transcript

## The trip

The direct road from Denver to Fort Collins looks like the obvious choice. It covers about sixty-five miles and takes roughly an hour and seventeen minutes. On this particular trip, the driver is carrying thirty-six thousand pounds. A band of wind and rain crosses the direct road just as the truck is due to pass through it. Would it be worth taking a longer route? That's the question we'll work through in Gradecast. The opening example uses recorded road geometry and simulated hourly weather so that you can repeat the comparison. The live forecast option uses the same planning logic with current data. All the times shown here are local to the device viewing the trip.

## Comparing routes

The three cards below the map correspond to the three roads above it. The direct option follows Interstate twenty-five. The western alternative runs through Boulder, and the eastern one goes through Greeley. Select a card to trace its road on the map. The solid line follows the selected route. Dashed lines keep the alternatives visible. The Greeley option adds about fifty minutes compared with the direct road. Look at the colored bars and the high-risk mileage on the two cards. The extra distance carries the truck around the weather band. The recommendation first rules out roads with any No Travel mileage. Among the remaining roads it compares severe miles, then high miles, then average risk. Travel time breaks a tie.

## Checkpoints and arrival times

Open the checkpoints view and select Interstate twenty-five. Each row shows where the truck is along the route, when it should reach that mile, and what wind, rain and snow are forecast there. The first row is the departure point. With ten-mile sampling, the next rows are at miles ten, twenty and thirty. The last interval ends at the destination even when it covers only a few miles. Distances come from road segments. The planner walks along those segments and accumulates their travel times until it reaches the checkpoint. A slow stretch of road therefore changes which forecast hour the truck reaches. You can also click a checkpoint on the map to inspect the same measurements.

## Looking ahead

There are two different time questions in this view. The checkpoint markers answer what a driver is likely to encounter as the truck moves. The colored corridor answers what the entire road looks like at one moment. Move the forecast control forward and watch the color change along the corridor. The displayed time moves with it, from departure through forty-eight hours later. The checkpoint markers keep their arrival-time risk. Turning the heatmap off makes those markers easier to see, and Fit routes brings the whole trip back into view after zooming in. The planner fetches the hourly series with the initial comparison, so dragging the slider doesn't repeatedly call the weather service.

## Changing the load

Consider the same trip with a heavier load. At thirty-six thousand pounds, a wind of forty miles per hour is High. Above forty thousand pounds, that same wind becomes Severe. Exactly forty thousand stays in the original category. There is another cutoff above thirty thousand pounds when the wind reaches forty-five. Under those conditions the checkpoint becomes No Travel. At fifty-five miles per hour every load is blocked. Set the load to forty-one thousand and compare again to apply those rules. The five risk levels also account for hourly rain and snowfall. Each checkpoint takes the worst applicable level. A mile of severe weather counts even if most of the route is dry and calm.

## Sampling and exposure

Switching the interval to twenty-five miles reduces the number of checkpoints. That's useful for a first pass on a long trip. It also makes it easier to miss a narrow band of weather. The comparison cards use miles of exposure because counting checkpoints would give a short final interval as much weight as a full one. Between two successive checkpoints, each reading represents the half of the interval closest to it. Add those half intervals and you recover the route's total distance. The test suite checks that accounting along with threshold boundaries, segment timing, and the case where every available road is blocked. In that case the app advises delaying departure.

## Live planning

For another trip, choose Live forecast. Enter two cities, using the full state name when a city name could be ambiguous. Coordinates work as well. Set a future departure, choose the load and spacing, and compare. Django resolves the endpoints, asks the routing service for alternatives, and requests hourly weather in batches along the roads. If the network offers fewer than three distinct options, the result tells you how many it found. A missing forecast produces a visible error. The sample trip stays available separately. These are planning estimates for weather exposure. Before dispatch, the driver still needs to check truck clearances, road restrictions and closures on the selected road.
