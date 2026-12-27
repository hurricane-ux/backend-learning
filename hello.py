N=6
edges = [(0,2),(1,2),(2,3),(2,4),(3,5),(4,5)]

indeg ={}
q =[]
for i in range(N):
    indeg[i]=0
for i in range(len(edges)):    
    indeg[edges[i][1]] += 1
for i in range(N):
    if indeg[i]==0:
        q.append(i)
count =0        
while q:
    node =q.pop(0)
    print(node)
    count +=1
    for i in range(len(edges)):
        if edges[i][0]==node:
            indeg[edges[i][1]]-=1
            if indeg[edges[i][1]]==0:
                q.append(edges[i][1])
  
if count !=N:
    print("Cycle exists")
