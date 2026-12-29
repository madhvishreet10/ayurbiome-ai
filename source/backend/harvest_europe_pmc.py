"""Discover research metadata only; no full-text reuse is implied."""
import json
import urllib.request
import urllib.parse

TOPICS = [
 "Ayurveda AND clinical trial", "Ayurveda AND systematic review",
 "medicinal plants AND phytochemistry", "Ayurveda AND toxicology",
 "Ayurveda AND dermatology", "Ayurveda AND pharmacognosy",
 "Panchakarma", "Ayurveda AND formulation standardization",
 "Ayurveda AND research methodology", "Ayurveda AND pharmacology",
]

def discover():
    records = {}
    for topic in TOPICS:
        params = urllib.parse.urlencode({"query":"("+topic+") AND OPEN_ACCESS:Y","format":"json","resultType":"core","pageSize":20})
        url = "https://www.ebi.ac.uk/europepmc/webservices/rest/search?"+params
        with urllib.request.urlopen(url,timeout=30) as response:
            data=json.load(response)
        for item in data.get("resultList",{}).get("result",[]):
            key=item.get("doi") or (item.get("source","")+":"+item.get("id",""))
            if not item.get("title") or not item.get("id"): continue
            records.setdefault(key,{"title":item["title"],"doi":item.get("doi"),"pmid":item.get("pmid"),"pmcid":item.get("pmcid"),"authors":item.get("authorString"),"year":item.get("pubYear"),"journal":item.get("journalTitle"),"source_url":"https://europepmc.org/article/"+item["source"]+"/"+item["id"],"rights_status":"METADATA_ONLY","reported_license":item.get("license"),"full_text_acquired":False,"topics":[]})["topics"].append(topic)
    return list(records.values())

if __name__=="__main__":
    print(json.dumps(discover(),ensure_ascii=False,indent=2))
