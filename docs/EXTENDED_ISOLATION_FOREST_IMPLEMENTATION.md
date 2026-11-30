# Extended Isolation Forest implementation
The research EIF creates fresh Gaussian normal vectors and uniformly selected intercept points inside each node's bounding box. Extension level controls how many dimensions remain in each hyperplane normal. This is node-level oblique partitioning, not a fixed rotation followed by IF.

Trees use independently sampled training subsets and a ceil(log2(sample size)) depth limit. Leaves use the same population path-length correction as IF. JSON stores hyperplane normals, thresholds, child indices and populations. The seed makes construction reproducible. Tests verify multi-coordinate normals, score direction, batch invariance and JSON round trips.

Approximate training cost O(trees × sample size × dimension × log(sample size)); inference O(trees × observations × dimension × depth), plus bounded node storage. No claim of bit-identical random sequences to the C++ reference.

Reference algorithm: Hariri, Kind and Brunner, Extended Isolation Forest. https://github.com/sahandha/eif

