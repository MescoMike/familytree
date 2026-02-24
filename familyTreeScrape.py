import graphviz
import logging
import scrapy
from scrapy.crawler import CrawlerProcess
import pandas as pd
import re

max_calls = 8

family_rows = []

def extract_dob(info_box):
    dob = info_box.xpath('//tr[th[contains(text(),\'Born\')]]/td[contains(@class, "infobox-data")]').extract_first()
    if dob:
        if((x := re.search('\d{1,2}\s\w{1,9}\s\d{2,4}\s*(?:AD|BC)*', dob)) is not None):
            return x.group()
        elif((x := re.search('\d{2}th\s[C|c]entury', dob)) is not None):
            return x.group()
        elif ((x := re.search('\d{2,4}\s*BC|AD', dob)) is not None):
            return x.group()
        elif ((x := re.search('\d{2,4}', dob)) is not None):
            return x.group()

    return ""

def extract_parent_link(info_box, relation):
    selector_string = '//tr[th[contains(text(),\'' + relation + '\')]]/td[contains(@class, "infobox-data")]//a/@href'
    parent_url = info_box.xpath(selector_string).extract_first()

    if(parent_url is not None):
        return parent_url

    secondary_selector_string  = '//tr[th[contains(text(),\'Parent\')]]/td[contains(@class, "infobox-data")]//li[contains(text(), \'' + relation.lower() + '\')]/a/@href'
    return info_box.xpath(secondary_selector_string).extract_first()

def add_edges(edge_from, edge_to, dataframe, graph):
    if edge_from is not None and edge_from in dataframe['url'].values:
        graph.edge(str(edge_from), str(edge_to), label='')

class FamilyTreeSpider(scrapy.Spider):

    name = 'family_scrape'
    depth = 0
    domain = 'https://en.wikipedia.org'
    prefix = '/wiki/'

    def get_id_from_url(self, url):
        if url is not None:
            return url.removeprefix(self.domain).removeprefix(self.prefix)

        return None

    def start_requests(self):
        yield scrapy.Request(url="https://en.wikipedia.org/wiki/Henry_VII_of_England", callback=self.parse)
        #yield scrapy.Request(url="https://en.wikipedia.org/wiki/Augustus", callback=self.parse)

    def parse(self, response):
        info_box = response.css("table.infobox")
        date_string = extract_dob(info_box)
        mum_dad_links = []

        mother_url = extract_parent_link(info_box, 'Mother')
        if(mother_url is not None):
            mum_dad_links.append(mother_url)

        father_url = extract_parent_link(info_box, 'Father')
        if(father_url is not None):
            mum_dad_links.append(father_url)

        name = response.css("#firstHeading > span::text").extract_first()
        family_rows.append([name, self.get_id_from_url(response.url), date_string, self.get_id_from_url(father_url), self.get_id_from_url(mother_url)])

        self.depth += 1

        if(self.depth < max_calls and len(mum_dad_links) > 0):
            yield from response.follow_all(urls=mum_dad_links, callback=self.parse)

logging.getLogger('scrapy').propagate = False
process = CrawlerProcess()

process.crawl(FamilyTreeSpider)
process.start()

family_members_df = pd.DataFrame(family_rows, columns=['name', 'url', 'dob', 'father', 'mother'])

print(family_members_df[['url', 'father']])


g = graphviz.Digraph('g', filename='famtree.gv',
                     node_attr={'shape': 'record', 'height': '.1'},
                     graph_attr={"concentrate": "true", "splines":"ortho"})

for index, row in family_members_df.iterrows():
    label_string = row['name'] + ' \\n ' + row['dob']
    # add node for each family member
    g.node(row['url'], label=label_string)

    #add edge for mother and father
    add_edges(row['father'], row["url"], family_members_df, g)
    add_edges(row['mother'], row["url"], family_members_df, g)


g.view()