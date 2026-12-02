a=[5,3,1,4,2]
def ssl(a:list):
    for i in range(5):
        min=i
        for j in range(i+1,5):
            if a[j]<a[min]:
                min=j
        t=a[i]
        a[i]=a[min]
        a[min]=t
    return a

def ssr(a:list,n:int = 0):
    if(n>=len(a)-1):
        return a
    min=n
    for i in range(n,len(a)):
        if a[i]<a[min]:
            min=i
    
    a[n],a[min]=a[min],a[n]
    return ss(a,n+1)

def merge(a:list) -> list:
    if(len(a)==1):
        return a
    mid=len(a)//2
    left=merge(a[:mid])
    right=merge(a[mid:])

    s=[]
    i=j=0
    while i<len(left) and j<len(right):
        if left[i]<right[j]:
            s.append(left[i])
            i+=1
        else:
            s.append(right[j])
            j+=1
    s.extend(left[i:])
    s.extend(right[j:])
    return s

# print(ssl(a))
# print(ssr(a))
print(merge(a))