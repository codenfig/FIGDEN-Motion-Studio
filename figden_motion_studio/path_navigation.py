"""Pure Python arc-length sampling for navigation paths."""
from bisect import bisect_right
from math import dist, isfinite

class NavigationPath:
    def __init__(self, points, closed=False):
        self.closed = bool(closed)
        self.points = []
        for point in points:
            p = tuple(float(v) for v in point)
            if len(p) != 3 or not all(isfinite(v) for v in p):
                raise ValueError("Expected finite XYZ points")
            if not self.points or dist(self.points[-1], p) > 1e-9:
                self.points.append(p)
        if self.closed and len(self.points) > 1 and dist(self.points[0], self.points[-1]) > 1e-9:
            self.points.append(self.points[0])
        if len(self.points) < 2:
            raise ValueError("Path needs two distinct points")
        self.distances = [0.0]
        for a, b in zip(self.points, self.points[1:]):
            self.distances.append(self.distances[-1] + dist(a, b))
        self.length = self.distances[-1]
        if not isfinite(self.length):
            raise ValueError("Invalid path length")

    def sample(self, distance):
        d = float(distance)
        if not isfinite(d):
            raise ValueError("Invalid travel distance")
        d = d % self.length if self.closed else max(0.0, min(self.length, d))
        i = min(len(self.points)-2, bisect_right(self.distances, d)-1)
        a, b = self.points[i:i+2]
        size = self.distances[i+1]-self.distances[i]
        t = (d-self.distances[i])/size
        tangent = tuple((y-x)/size for x,y in zip(a,b))
        return tuple(x+(y-x)*t for x,y in zip(a,b)), tangent

    def at_time(self, seconds, speed=1.4):
        seconds, speed = float(seconds), float(speed)
        if not isfinite(seconds) or not isfinite(speed) or speed <= 0:
            raise ValueError("Expected finite time and positive speed")
        return self.sample(seconds*speed)
