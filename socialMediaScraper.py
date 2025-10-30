import os
import re
import sys
import time
import json
import boto3
import urllib
import base64
import logging
import requests
import datetime
from bs4 import BeautifulSoup
from selenium import webdriver
from botocore.exceptions import NoCredentialsError
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.action_chains import ActionChains
from selenium.common import SessionNotCreatedException, TimeoutException
from selenium.common.exceptions import WebDriverException, NoSuchElementException

# Configure logging
log_file_path = 'logFile.txt'
logging.basicConfig(filename=log_file_path, level=logging.INFO, format='%(asctime)s:%(levelname)s:%(message)s')
logger = logging.getLogger('coupon crawler')
# logging.getLogger('selenium-wire').setLevel(logging.CRITICAL)
logging.getLogger('seleniumwire').propagate = False
logger.setLevel(logging.INFO)

# Clear the content of the log file
with open(log_file_path, 'w'):
    pass

# Set up console handler
ch = logging.StreamHandler(sys.stdout)
formatter = logging.Formatter('%(asctime)s - %(filename)s:%(lineno)d - %(levelname)s - %(message)s')
ch.setLevel(logging.INFO)
ch.setFormatter(formatter)
logger.addHandler(ch)

AWS_ACCESS_KEY = ""
AWS_SECRET_KEY = ""
AWS_REGION = "us-west-2"
S3_BUCKET_NAME = ""
s3 = boto3.client('s3', aws_access_key_id=AWS_ACCESS_KEY, aws_secret_access_key=AWS_SECRET_KEY,
                  region_name=AWS_REGION)

chrome_driver_path = r"D:\codeing_at_progress\PythonBasics\U_S\data_scraper_for_AI\chromedriver-win64\chromedriver.exe"
screenshot_directory = r"D:\codeing_at_progress\PythonBasics\U_S\data_scraper_for_AI\screenshots"
user_profile = r"D:\codeing_at_progress\PythonBasics\U_S\data_scraper_for_AI\profiles\profile1"
cookie_file = r"D:\codeing_at_progress\PythonBasics\U_S\data_scraper_for_AI\cookies_fold\twitter_cookies.json"
depthoutput = r"D:\codeing_at_progress\PythonBasics\U_S\data_scraper_for_AI\outputs"


def file_uploader_api(file_path, filetype, tooltype, cl_name):
    filename = os.path.basename(file_path)
    logger.info(f"Filename: {filename}")
    url = "https://reports.vptdigital.com/EvidencesApi/api/SaveFiles/upload"

    payload = {'filename': filename,
               'filetype': filetype,
               'tooltype': tooltype,
               'clientname': cl_name}
    files = [
        ('file', (filename, open(file_path, 'rb'), 'application/octet-stream'))
    ]

    headers = {
        'X-Client-Token': 'vptdigital09082025'
    }

    # response = requests.request("POST", url, data=payload, files=files)
    response = requests.request("POST", url, headers=headers, data=payload, files=files)

    logger.info(f"status: {response.status_code}")
    logger.info(response.text)
    logger.info(response.json())
    upload_path = response.json().get('filePath').replace('\\', '/')

    return upload_path


def get_screenshot(driver, screenshot_directory):
    try:
        try:
            paath = "div[class='lightbox-wrapper']"
            extr = driver.find_element(By.CSS_SELECTOR, paath)
            if extr:
                close_selector = "div[class='lightbox-wrapper'] button[aria-label='Close']"
                close_button = WebDriverWait(driver, 10).until(
                    EC.element_to_be_clickable((By.CSS_SELECTOR, close_selector))
                )
                ActionChains(driver).move_to_element(close_button).click().perform()
        except Exception as e:
            pass
        logger.info("take screenshot")
        # driver.find_element(By.TAG_NAME, 'body').send_keys(Keys.CONTROL + Keys.HOME)

        # Wait for the page to load after scrolling
        time.sleep(2)  # Adjust the wait time as needed
        metrics = driver.execute_cdp_cmd("Page.getLayoutMetrics", {})
        logger.info('*************************here*************************')
        screenshot_data = driver.execute_cdp_cmd(
            "Page.captureScreenshot",
            {
                "clip": {
                    "x": 0,
                    "y": 0,
                    "width": metrics["contentSize"]["width"],
                    "height": metrics["contentSize"]["height"],
                    "scale": 1,
                },
                "captureBeyondViewport": True,
            },
        )["data"]
        imagedata = base64.b64decode(screenshot_data)
        current_datetime = datetime.datetime.now().strftime("%Y%m%d%H%M%S")
        screenshot_filename = f'{"Image"}_{current_datetime}.png'
        screenshot_file_path = rf'{screenshot_directory}\{screenshot_filename}'
        logger.info(f"screenshot_file_path: {screenshot_file_path}")
        with open(screenshot_file_path, 'wb') as file:
            file.write(imagedata)

        try:
            logger.info(f"uploading image to local")
            filtype = 'image'
            tltype = 'Adware'
            client_name = 'shopify'
            screenshot_file_path = file_uploader_api(screenshot_file_path, filtype, tltype, client_name)
            # body["warcFilePath"] = up_up_path
            logger.info(f"ScreenShot uploaded to local: {screenshot_file_path}")
        except Exception as ie:
            logger.info(f"error while uploading image to local: {ie}")
            screenshot_file_path = ""
            # """upload screenshot on s3"""
            # s3_screenshot_key = f'{screenshot_filename}'  # The key (path) in the S3 bucket
            # try:
            #     with open(screenshot_file_path, 'rb') as screenshot_file:
            #         s3.upload_fileobj(screenshot_file, S3_BUCKET_NAME, s3_screenshot_key)
            #     logger.info(f'Screenshot uploaded to S3: {s3_screenshot_key}')
            #     screenshot_file_path = f'https://{S3_BUCKET_NAME}.s3.amazonaws.com/{s3_screenshot_key}'
            #     logger.info(f's3_screenshot_url: {screenshot_file_path}')
            # except FileNotFoundError:
            #     logger.info(f'The file {screenshot_filename} was not found.')
            # except NoCredentialsError:
            #     logger.info('Credentials not available. Please check your AWS credentials.')
    except Exception as e:
        logger.info(f"Error capturing screenshot: {e}")
        screenshot_file_path = ""
        logger.info(f"Exception occurred: {e}")
    return screenshot_file_path


def get_all_a_tag_urls(red_url):
    """
    Fetches the page and returns all href URLs from <a> tags.
    """
    data = {
        "f_href": "",
        "href": ""
    }
    try:
        resp_1 = requests.get(red_url, timeout=10, allow_redirects=True)
        final_url = resp_1.url
        data['f_href'] = red_url
        data['href'] = final_url
        return data
    except Exception as e:
        print(f"Error: {e}")
        return data


def instagram_scraper(inputt, domain):
    prefs = {"profile.default_content_setting_values.notifications": 2}
    edge_options = Options()
    edge_options.use_chromium = True
    edge_options.add_experimental_option("prefs", prefs)
    # edge_options.add_argument(f"--load-extension={har_extension_path}")
    edge_options.add_argument("--log-level=0")
    edge_options.add_argument("--disable-features=PermissionsPolicyFeatures")
    edge_options.add_argument("--disable-blink-features=AutomationControlled")
    edge_options.add_argument('--enable-chrome-browser-cloud-management')
    edge_options.add_argument('--ignore-certificate-errors')
    edge_options.add_argument("--disable-restore-session-state")
    edge_options.add_argument("--disable-popup-blocking")
    edge_options.add_argument("--disable-notifications")
    edge_options.add_experimental_option("useAutomationExtension", False)
    edge_options.add_experimental_option("excludeSwitches", ["enable-automation"])
    edge_options.add_argument("--disable-gpu")
    edge_options.add_argument("accept-language=en-US,en;q=0.9")
    edge_options.add_argument("accept-encoding=gzip, deflate, br")
    edge_options.add_argument(f"user-data-dir={user_profile}")
    insta_data = {
        "taskId": inputt.get("taskId"),
        "projectId": inputt.get("projectId"),
        "domain": "",
        "language": "",
        "AutomationStart": "",
        "category": inputt.get('category'),
        "subcategory": "",
        "logic": "",
        "integrationUrl": "",
        "description": "",
        "voilation": [],
        "screenshotPath": "",
        "errorStatus": 0,
        "errorMessage": "",
        "errorStack": "",
        "AutomationEnd": ""
    }
    # domains = domain.get('domain')
    current_datetime_main = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    insta_data_list = []
    # for domain in domains:

    mainUrl = domain.get('url')
    insta_data["domain"] = f"{mainUrl}"
    insta_data["subcategory"] = domain.get('subcategory')
    insta_data["language"] = domain.get('language')
    driver = webdriver.Chrome(service=Service(chrome_driver_path), options=edge_options)
    driver.maximize_window()
    time.sleep(3)
    driver.get(mainUrl)
    # time.sleep(3000)
    foundingFlag = 0
    try:
        cookies = WebDriverWait(driver, 21).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, 'button[class="_a9-- _ap36 _asz1"]'))
        )
        cookies.click()
        time.sleep(5)
    except Exception as e:
        logger.info(f"no cookies button")

    try:
        js_query = """document.querySelector('div[class*="html-div x14z9mp xat24cr x1lziwak xexx8yu xyri2b x18d9i69 x1c1uobl x9f619 x5lhr3w"] span[class*="x1lliihq x1plvlek xryxfnj"]').click();"""
        driver.execute_script(js_query)
    except Exception as e:
        logger.info("error while clicking on more")

    try:
        profileDescription_tag = driver.find_element(By.CSS_SELECTOR,
                                                     'div[class*="html-div x14z9mp xat24cr x1lziwak xexx8yu xyri2b x18d9i69 x1c1uobl x9f619 x5lhr3w"]')
        profileDescription = profileDescription_tag.text
    except Exception as e:
        logger.info(f"error while profile description")
        profileDescription = ""

    logger.info(f"profileDescription: {profileDescription}")

    try:
        des_links = driver.find_elements(By.CSS_SELECTOR,
                                         'div[class*="html-div x14z9mp xat24cr x1lziwak xexx8yu xyri2b x18d9i69 x1c1uobl x9f619 x5lhr3w"] a')
        links = list(map(lambda link: link.get_attribute('href'), des_links))
    except Exception as e1:
        links = []

    logger.info(f"links: {links}")
    screenshot_sec = get_screenshot(driver, screenshot_directory)
    insta_data["screenshotPath"] = screenshot_sec
    try:
        profileDescription_tag = driver.find_element(By.CSS_SELECTOR,
                                                     'div[class*="html-div x14z9mp xat24cr x1lziwak xexx8yu xyri2b x18d9i69 x1c1uobl x9f619 x5lhr3w"]')
        profileDescription = profileDescription_tag.text
        des_url_match = re.findall(r"(?:https?://|http://)?(?:[\w-]+\.)+[a-z]{2,}(?:/\S+)?", profileDescription, flags=re.IGNORECASE)

    except:
        des_url_match = []
    links = des_url_match + links
    links = list(set(links))
    pod_list_ins = []
    for url in links:
        current_datetime1 = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        insta_data['AutomationStart'] = current_datetime1
        insta_data["logic"] = "IG_Bio"
        try:
            insta_data["integrationUrl"] = f"{mainUrl}"
            postdata = {
                "url": "",
                "landingUrl": "",
                "screenshotPath": "",
                "brand": ""
            }
            if not url.__contains__("https") or not url.__contains__("url"):
                url = "https://" + url
            logger.info(f"Navigating to shopify url: {url}")
            # logger.info(f"post_url: {url}")
            try:
                driver.get(url)
                final_url = driver.current_url

                logger.info(f"landingUrl: {final_url}")
                time.sleep(3)

                screenshot_land = get_screenshot(driver, screenshot_directory)
                postdata["screenshotPath"] = screenshot_land
                postdata["url"] = url
                final_url = driver.current_url
                postdata["landingUrl"] = final_url
                shop_params = ["irgwc=1"]
                shop_domains = ["shopify."]
                ebay_params = ["mkcid=1", "mkevt=1"]
                ebay_domains = ['ebay.ph', 'ebay.co.uk', 'ebay.de', 'ebay.com.au', 'ebay.com', 'ebay.nl', 'ebay.ca',
                                'ebay.fr', 'ebay.co.jp', 'ebay.pl', 'ebay.vn', 'tw.ebay.com', 'ebay.com.hk', 'ebay.com.my',
                                'ebay.com.sg', 'ebay.ch', 'ebay.co.th', 'ebay.it', 'ebay.ie', 'ebay.be', 'gmarket.co.kr',
                                'ebay.com.mx', 'ebay.se', 'ebay.es', 'ebay.at']
                if any(sd in final_url for sd in shop_domains) and any(p in final_url for p in shop_params):
                    """any(sd in final_url for sd in shop_domains)"""
                    postdata["brand"] = "shopify"
                    foundingFlag = 1
                    driver.close()
                if any(ed in final_url for ed in ebay_domains) and any(p in final_url for p in ebay_params):
                    """any(ed in final_url for ed in ebay_domains)"""
                    postdata["brand"] = "ebay"
                    foundingFlag = 1
                    driver.close()
                pod_list_ins.append(postdata.copy())
                if foundingFlag == 1:
                    break
            except Exception as ig1e:
                pass
            insta_data["description"] = profileDescription
            time.sleep(6)
            insta_data["voilation"] = pod_list_ins
        except TimeoutException as e:
            logger.info('time outs')
            # driver = webdriver.Chrome(service=Service(chrome_driver_path), options=options)
            insta_data['errorMessage'] = 'Time Out'
            insta_data['errorStatus'] = 1
            insta_data['errorStack'] = str(e)
            # rettuinsta_data)
            try:
                driver.quit()
            except Exception as e:
                # print(f'{e}')
                logger.info(f'{e}')

            time.sleep(5)
        except SessionNotCreatedException as e:
            logger.info(f'SessionNotCreatedException: {e}')
            # driver = webdriver.Chrome(service=Service(chrome_driver_path), options=options)
            insta_data['errorMessage'] = 'Session Not Created'
            insta_data['errorStatus'] = 1
            insta_data['errorStack'] = str(e)
            # finalBody.append(insta_data)
            try:
                driver.quit()
            except Exception as e:
                # print(f'{e}')
                logger.info(f'{e}')

            time.sleep(5)
            # continue
        except WebDriverException as e:
            logger.info(f"WebDriverException: {e}")
            # driver = webdriver.Chrome(service=Service(chrome_driver_path), options=options)
            insta_data['errorMessage'] = 'Web Driver Exception'
            insta_data['errorStatus'] = 1
            insta_data['errorStack'] = str(e)
            # finalBody.append(insta_data)
            try:
                driver.quit()
            except Exception as e:
                # print(f'{e}')
                logger.info(f'{e}')

            time.sleep(5)
            # continue
        except ConnectionResetError as e:
            logger.info(f'ConnectionResetError: {e}')
            # driver = webdriver.Chrome(service=ServaD:\codeing_at_progress\Project_OLM\OLM_project_de\networklog\20241217150747fiddler_log.saz
            # ice(chrome_driver_path), options=options)
            insta_data['errorMessage'] = 'Connection Reset'
            insta_data['errorStatus'] = 1
            insta_data['errorStack'] = str(e)
            # finalBody.append(insta_data)
            try:
                driver.quit()
            except Exception as e:
                # print(f'{e}')
                logger.info(f'{e}')

            time.sleep(5)
            # continue
        except urllib.error.URLError as e:
            logger.info(f'urllib.error.URLError: {e}')
            # driver = webdriver.Chrome(service=Service(chrome_driver_path), options=options)
            insta_data['errorMessage'] = 'urllib Error'
            insta_data['errorStatus'] = 1
            insta_data['errorStack'] = str(e)
            insta_data['AutomationEnd'] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            # finalBody.append(insta_data)
            try:
                driver.quit()
            except Exception as e:
                # print(f'{e}')
                logger.info(f'{e}')

            time.sleep(5)
            # continue
        except KeyboardInterrupt:
            # Allow the user to interrupt the script with Ctrl+C
            pass
        finally:
            current_datetime1 = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            insta_data['AutomationEnd'] = current_datetime1
            insta_data_list.append(insta_data.copy())

    if foundingFlag == 0:
        logger.info("no ebay/shopify link found, moving to highlight")
        pod_list_ins.clear()
        insta_data_list.clear()
        driver.get(mainUrl)
        time.sleep(3)
        current_datetime1 = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        insta_data['AutomationStart'] = current_datetime1
        insta_data["logic"] = "IG_Highlight"
        try:
            postdata = {
                "url": "",
                "landingUrl": "",
                "screenshotPath": "",
                "brand": ""
            }
            try:
                js_q = """document.querySelector('ul[class="_acay"] li[tabindex="-1"] div[class="x1upo8f9 xpdipgo xamitd3 x1n2onr6 x87ps6o x1ypdohk"]').click();"""
                driver.execute_script(js_q)
                time.sleep(3)
            except:
                logger.info("unable to open highlight")
            screenshot_sec = get_screenshot(driver, screenshot_directory)
            insta_data["screenshotPath"] = screenshot_sec
            high_url = driver.current_url
            insta_data["integrationUrl"] = f"{high_url}"
            try:
                total_high = driver.find_elements(By.CSS_SELECTOR, 'div[class="x1ned7t2 x78zum5"] div')
            except:
                total_high = []

            total_high_len = len(total_high)
            for i in range(total_high_len):

                try:
                    js_q = """document.querySelector('div[class="x78zum5"] div[class="x6s0dn4 x78zum5 xdt5ytf xl56j7k"]').click();"""
                    driver.execute_script(js_q)
                except:
                    logger.info("unable to stop highlight")

                try:
                    js_qq = """document.querySelector('div[class="x1i10hfl x1qjc9v5 xjbqb8w xjqpnuy xc5r6h4 xqeqjp1 x1phubyo x13fuv20 x18b5jzi x1q0q8m5 x1t7ytsu x972fbf x10w94by x1qhh985 x14e42zd x9f619 x1ypdohk xdl72j9 x2lah0s x3ct3a4 xdj266r x14z9mp xat24cr x1lziwak x2lwn1j xeuugli xexx8yu xyri2b x18d9i69 x1c1uobl x16tdsg8 x1hl2dhg x1ja2u2z x1t137rt x1fmog5m xu25z0z x140muxe xo1y3bh x3nfvp2 x1q0g3np x87ps6o x1lku1pv x1a2a7pz x67bb7w x10l6tqk x5ve5x3"]').click();"""
                    driver.execute_script(js_qq)
                    time.sleep(2)
                except:
                    logger.info("not found error")
                try:
                    ebay_link = driver.find_element(By.CSS_SELECTOR,
                                                    'div[class="x1i5p2am x1whfx0g xr2y4jy x1ihp6rs x1wp8tw6 x78zum5 xdt5ytf x5yr21d x6ikm8r x10wlt62 x1n2onr6 xh8yej3 xp10ets"] a').get_attribute(
                        "href")
                except:
                    ebay_link = ""
                try:
                    high_description = driver.find_element(By.CSS_SELECTOR,
                                                           'div[class="x5yr21d x1n2onr6 xh8yej3"] div[class="x5yr21d x1n2onr6 xh8yej3"] img').get_attribute(
                        "alt")
                except:
                    high_description = ""
                insta_data["description"] = high_description
                if ebay_link:
                    try:
                        driver.execute_script("window.open('');")
                        driver.switch_to.window(driver.window_handles[-1])
                        if not ebay_link.__contains__("https") or not ebay_link.__contains__("url"):
                            ebay_link = "https://" + ebay_link
                        logger.info(f"Navigating to shopify url: {ebay_link}")
                        driver.get(ebay_link)
                        final_url = driver.current_url
                        logger.info(f"landingUrl: {final_url}")
                        postdata["url"] = ebay_link
                        time.sleep(3)
                        # final_url = driver.current_url
                        postdata["landingUrl"] = final_url
                        logger.info(f"landing url: {driver.current_url}")
                        landing_screenshot = get_screenshot(driver, screenshot_directory)
                        postdata["screenshotPath"] = landing_screenshot
                        shop_params = ["irgwc=1"]
                        shop_domains = ["shopify."]
                        ebay_params = ["mkcid=1", "mkevt=1"]
                        ebay_domains = ['ebay.ph', 'ebay.co.uk', 'ebay.de', 'ebay.com.au', 'ebay.com', 'ebay.nl', 'ebay.ca',
                                        'ebay.fr', 'ebay.co.jp', 'ebay.pl', 'ebay.vn', 'tw.ebay.com', 'ebay.com.hk',
                                        'ebay.com.my',
                                        'ebay.com.sg', 'ebay.ch', 'ebay.co.th', 'ebay.it', 'ebay.ie', 'ebay.be',
                                        'gmarket.co.kr',
                                        'ebay.com.mx', 'ebay.se', 'ebay.es', 'ebay.at']
                        if any(sd in final_url for sd in shop_domains) and any(p in final_url for p in shop_params):
                            """any(sd in final_url for sd in shop_domains)"""
                            postdata["brand"] = "shopify"
                            foundingFlag = 1
                            driver.close()
                        if any(ed in final_url for ed in ebay_domains) and any(p in final_url for p in ebay_params):
                            """any(ed in final_url for ed in ebay_domains)"""
                            postdata["brand"] = "ebay"
                            foundingFlag = 1
                            driver.close()
                        pod_list_ins.append(postdata.copy())
                        # foundingFlag = 0
                        if foundingFlag == 1:
                            break
                        else:
                            driver.switch_to.window(driver.window_handles[0])
                            try:
                                js_qqq = """document.querySelector('div[class="x1ey2m1c x78zum5 xdt5ytf xl56j7k x67bb7w x10l6tqk x13vifvy x13ts1pm"] div[class="x6s0dn4 x78zum5 xdt5ytf xl56j7k"]').click();"""
                                driver.execute_script(js_qqq)
                            except:
                                logger.info("ok")
                    except:
                        pass
            # insta_data["description"] = ""
            time.sleep(6)
            insta_data["voilation"] = pod_list_ins
        except TimeoutException as e:
            logger.info('time outs')
            # driver = webdriver.Chrome(service=Service(chrome_driver_path), options=options)
            insta_data['errorMessage'] = 'Time Out'
            insta_data['errorStatus'] = 1
            insta_data['errorStack'] = str(e)
            # rettuinsta_data)
            try:
                driver.quit()
            except Exception as e:
                # print(f'{e}')
                logger.info(f'{e}')

            time.sleep(5)
        except SessionNotCreatedException as e:
            logger.info(f'SessionNotCreatedException: {e}')
            # driver = webdriver.Chrome(service=Service(chrome_driver_path), options=options)
            insta_data['errorMessage'] = 'Session Not Created'
            insta_data['errorStatus'] = 1
            insta_data['errorStack'] = str(e)
            # finalBody.append(insta_data)
            try:
                driver.quit()
            except Exception as e:
                # print(f'{e}')
                logger.info(f'{e}')

            time.sleep(5)
            # continue
        except WebDriverException as e:
            logger.info(f"WebDriverException: {e}")
            # driver = webdriver.Chrome(service=Service(chrome_driver_path), options=options)
            insta_data['errorMessage'] = 'Web Driver Exception'
            insta_data['errorStatus'] = 1
            insta_data['errorStack'] = str(e)
            # finalBody.append(insta_data)
            try:
                driver.quit()
            except Exception as e:
                # print(f'{e}')
                logger.info(f'{e}')

            time.sleep(5)
            # continue
        except ConnectionResetError as e:
            logger.info(f'ConnectionResetError: {e}')
            # driver = webdriver.Chrome(service=ServaD:\codeing_at_progress\Project_OLM\OLM_project_de\networklog\20241217150747fiddler_log.saz
            # ice(chrome_driver_path), options=options)
            insta_data['errorMessage'] = 'Connection Reset'
            insta_data['errorStatus'] = 1
            insta_data['errorStack'] = str(e)
            # finalBody.append(insta_data)
            try:
                driver.quit()
            except Exception as e:
                # print(f'{e}')
                logger.info(f'{e}')

            time.sleep(5)
            # continue
        except urllib.error.URLError as e:
            logger.info(f'urllib.error.URLError: {e}')
            # driver = webdriver.Chrome(service=Service(chrome_driver_path), options=options)
            insta_data['errorMessage'] = 'urllib Error'
            insta_data['errorStatus'] = 1
            insta_data['errorStack'] = str(e)
            insta_data['AutomationEnd'] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            # finalBody.append(insta_data)
            try:
                driver.quit()
            except Exception as e:
                # print(f'{e}')
                logger.info(f'{e}')

            time.sleep(5)
            # continue
        except KeyboardInterrupt:
            # Allow the user to interrupt the script with Ctrl+C
            pass
        finally:
            current_datetime1 = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            insta_data['AutomationEnd'] = current_datetime1
            insta_data_list.append(insta_data.copy())

    if foundingFlag == 0:
        pod_list_ins.clear()
        insta_data_list.clear()
        logger.info("no ebay link found, moving to posts")
        driver.get(mainUrl)
        time.sleep(6)
        try:
            post_tag = WebDriverWait(driver, 21).until(
                EC.presence_of_all_elements_located((By.CSS_SELECTOR, 'div[class="xg7h5cd x1n2onr6"] a'))
            )

            post_urls = list(map(lambda post: post.get_attribute('href'), post_tag))
        except Exception as e:
            logger.info(f"Error fetching reels")
            post_urls = []
        insta_data["logic"] = "IG_Posts"
        post_urls = ["https://www.instagram.com/reel/DNyGnav5ARO/"]
        for post_url in post_urls[:1]:
            current_datetime1 = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            insta_data['AutomationStart'] = current_datetime1
            try:
                insta_data["integrationUrl"] = f"{post_url}"
                postdata = {
                    "url": "",
                    "landingUrl": "",
                    "screenshotPath": "",
                    "brand": ""
                }
                logger.info(f"post_url: {post_url}")
                driver.get(post_url)
                time.sleep(3)
                try:
                    # Wait for the close button to appear
                    WebDriverWait(driver, 10).until(
                        EC.presence_of_element_located((By.CSS_SELECTOR, 'svg[aria-label="Close"]'))
                    )

                    # Execute JavaScript to close the popup
                    try:
                        js_query = """document.querySelector('svg[aria-label="Close"]').closest('[role="button"]').click();"""
                        driver.execute_script(js_query)
                    except Exception:
                        pass
                    try:
                        js_query = """document.querySelector('svg[aria-label="Close"]')
                        ?.closest('button, [role="button"]')
                        ?.click();"""
                        driver.execute_script(js_query)
                    except Exception:
                        pass
                    logger.info("Popup closed successfully.")
                except Exception as e:
                    logger.info(f"Error processing post")

                screenshot_sec = get_screenshot(driver, screenshot_directory)

                insta_data["screenshotPath"] = screenshot_sec
                description_insta = driver.find_element(By.CSS_SELECTOR,
                                                        'span[class="x193iq5w xeuugli x13faqbe x1vvkbs xt0psk2 x1i0vuye xvs91rp xo1l8bm x5n08af x10wh9bi xpm28yp x8viiok x1o7cslx x126k92a"]').text

                des_link_insta = driver.find_elements(By.CSS_SELECTOR,
                                                      'span[class="x193iq5w xeuugli x13faqbe x1vvkbs xt0psk2 x1i0vuye xvs91rp xo1l8bm x5n08af x10wh9bi xpm28yp x8viiok x1o7cslx x126k92a"] a')
                logger.info(f"description: {description_insta}")
                des_url_match = re.findall(r"(?:https?://)?[\w.-]+\.[a-z]{2,}/\S*", str(description_insta).strip())

                pod_list_ins = []
                dis_url_l = []
                for dum in des_url_match:
                    dis_url_l.append(dum)

                for dli in des_link_insta:
                    if dli:
                        dli_url = dli.get_attribute('href')
                        dis_url_l.append(dli_url)

                for url in list(set(dis_url_l))[:3]:
                    postdata["url"] = url
                    time.sleep(3)
                    if not url.__contains__("https") or not url.__contains__("http"):
                        url = "https://" + url
                    logger.info(f"Navigating to shopify url: {url}")
                    # logger.info(f"post_url: {url}")
                    driver.get(url)
                    final_url = driver.current_url

                    logger.info(f"landingUrl: {final_url}")
                    time.sleep(5)
                    # driver.get(final_url)
                    postdata["landingUrl"] = final_url
                    logger.info(f"landing url: {driver.current_url}")
                    landing_screenshot = get_screenshot(driver, screenshot_directory)
                    postdata["screenshotPath"] = landing_screenshot
                    shop_params = ["irgwc=1"]
                    shop_domains = ["shopify."]
                    ebay_params = ["mkcid=1", "mkevt=1"]
                    ebay_domains = ['ebay.ph', 'ebay.co.uk', 'ebay.de', 'ebay.com.au', 'ebay.com', 'ebay.nl', 'ebay.ca',
                                    'ebay.fr', 'ebay.co.jp', 'ebay.pl', 'ebay.vn', 'tw.ebay.com', 'ebay.com.hk',
                                    'ebay.com.my',
                                    'ebay.com.sg', 'ebay.ch', 'ebay.co.th', 'ebay.it', 'ebay.ie', 'ebay.be',
                                    'gmarket.co.kr',
                                    'ebay.com.mx', 'ebay.se', 'ebay.es', 'ebay.at']
                    if any(sd in final_url for sd in shop_domains) and any(p in final_url for p in shop_params):
                        """any(sd in final_url for sd in shop_domains)"""
                        postdata["brand"] = "shopify"
                        foundingFlag = 1
                        driver.close()
                    if any(ed in final_url for ed in ebay_domains) and any(p in final_url for p in ebay_params):
                        """any(ed in final_url for ed in ebay_domains)"""
                        postdata["brand"] = "ebay"
                        foundingFlag = 1
                        driver.close()
                    pod_list_ins.append(postdata.copy())
                    if foundingFlag == 1:
                        break
                    logger.info(f"postdata: {postdata}")
                insta_data["description"] = description_insta
                time.sleep(6)
                print(f"pod_list_ins: {pod_list_ins}")
                insta_data["voilation"] = pod_list_ins
                if foundingFlag == 1:
                    break

            except TimeoutException as e:
                logger.info('time outs')
                # driver = webdriver.Chrome(service=Service(chrome_driver_path), options=options)
                insta_data['errorMessage'] = 'Time Out'
                insta_data['errorStatus'] = 1
                insta_data['errorStack'] = str(e)
                # rettuinsta_data)
                try:
                    driver.quit()
                except Exception as e:
                    # print(f'{e}')
                    logger.info(f'{e}')

                time.sleep(5)
            except SessionNotCreatedException as e:
                logger.info(f'SessionNotCreatedException: {e}')
                # driver = webdriver.Chrome(service=Service(chrome_driver_path), options=options)
                insta_data['errorMessage'] = 'Session Not Created'
                insta_data['errorStatus'] = 1
                insta_data['errorStack'] = str(e)
                # finalBody.append(insta_data)
                try:
                    driver.quit()
                except Exception as e:
                    # print(f'{e}')
                    logger.info(f'{e}')

                time.sleep(5)
                # continue
            except WebDriverException as e:
                logger.info(f"WebDriverException: {e}")
                # driver = webdriver.Chrome(service=Service(chrome_driver_path), options=options)
                insta_data['errorMessage'] = 'Web Driver Exception'
                insta_data['errorStatus'] = 1
                insta_data['errorStack'] = str(e)
                # finalBody.append(insta_data)
                try:
                    driver.quit()
                except Exception as e:
                    # print(f'{e}')
                    logger.info(f'{e}')

                time.sleep(5)
                # continue
            except ConnectionResetError as e:
                logger.info(f'ConnectionResetError: {e}')
                # driver = webdriver.Chrome(service=ServaD:\codeing_at_progress\Project_OLM\OLM_project_de\networklog\20241217150747fiddler_log.saz
                # ice(chrome_driver_path), options=options)
                insta_data['errorMessage'] = 'Connection Reset'
                insta_data['errorStatus'] = 1
                insta_data['errorStack'] = str(e)
                # finalBody.append(insta_data)
                try:
                    driver.quit()
                except Exception as e:
                    # print(f'{e}')
                    logger.info(f'{e}')

                time.sleep(5)
                # continue
            except urllib.error.URLError as e:
                logger.info(f'urllib.error.URLError: {e}')
                # driver = webdriver.Chrome(service=Service(chrome_driver_path), options=options)
                insta_data['errorMessage'] = 'urllib Error'
                insta_data['errorStatus'] = 1
                insta_data['errorStack'] = str(e)
                insta_data['AutomationEnd'] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                # finalBody.append(insta_data)
                try:
                    driver.quit()
                except Exception as e:
                    # print(f'{e}')
                    logger.info(f'{e}')

                time.sleep(5)
                # continue
            except KeyboardInterrupt:
                # Allow the user to interrupt the script with Ctrl+C
                pass
            finally:
                current_datetime1 = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                insta_data['AutomationEnd'] = current_datetime1
                insta_data_list.append(insta_data.copy())

    if foundingFlag == 0:
        pod_list_ins.clear()
        insta_data_list.clear()
        logger.info("no ebay link found, moving to reels")
        driver.get(mainUrl)
        time.sleep(6)
        try:
            js_query3 = """document.querySelector('div[class="html-div xdj266r x14z9mp xat24cr x1lziwak xexx8yu xyri2b x18d9i69 x1c1uobl x6s0dn4 x78zum5 x1r8uery x1iyjqo2 xs83m0k xl56j7k xg7l0n3"] a[href*="reel"]').click();"""
            driver.execute_script(js_query3)
        except:
            logger.info("error while clicking on reels")
        time.sleep(2)

        try:
            post_tag = WebDriverWait(driver, 21).until(
                EC.presence_of_all_elements_located((By.CSS_SELECTOR, 'div[class="xg7h5cd x1n2onr6"] a'))
            )

            post_urls = list(map(lambda post: post.get_attribute('href'), post_tag))
        except Exception as e:
            logger.info(f"Error fetching posts/ reels")
            post_urls = []
        insta_data["logic"] = "IG_Reels"
        for post_url in post_urls[:1]:
            current_datetime1 = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            insta_data['AutomationStart'] = current_datetime1
            try:
                insta_data["integrationUrl"] = f"{post_url}"
                postdata = {
                    "url": "",
                    "landingUrl": "",
                    "screenshotPath": "",
                    "brand": ""
                }
                logger.info(f"post_url: {post_url}")
                driver.get(post_url)
                time.sleep(3)
                try:
                    # Wait for the close button to appear
                    WebDriverWait(driver, 10).until(
                        EC.presence_of_element_located((By.CSS_SELECTOR, 'svg[aria-label="Close"]'))
                    )

                    # Execute JavaScript to close the popup
                    try:
                        js_query = """document.querySelector('svg[aria-label="Close"]').closest('[role="button"]').click();"""
                        driver.execute_script(js_query)
                    except Exception:
                        pass
                    try:
                        js_query = """document.querySelector('svg[aria-label="Close"]')
                        ?.closest('button, [role="button"]')
                        ?.click();"""
                        driver.execute_script(js_query)
                    except Exception:
                        pass
                    logger.info("Popup closed successfully.")
                except Exception as e:
                    logger.info(f"Error processing post")

                screenshot_sec = get_screenshot(driver, screenshot_directory)

                insta_data["screenshotPath"] = screenshot_sec
                description_insta = driver.find_element(By.CSS_SELECTOR,
                                                        'span[class="x193iq5w xeuugli x13faqbe x1vvkbs xt0psk2 x1i0vuye xvs91rp xo1l8bm x5n08af x10wh9bi xpm28yp x8viiok x1o7cslx x126k92a"]').text

                des_link_insta = driver.find_elements(By.CSS_SELECTOR,
                                                      'span[class="x193iq5w xeuugli x13faqbe x1vvkbs xt0psk2 x1i0vuye xvs91rp xo1l8bm x5n08af x10wh9bi xpm28yp x8viiok x1o7cslx x126k92a"] a')
                logger.info(f"description: {description_insta}")
                des_url_match = re.findall(r"(?:https?://)?[\w.-]+\.[a-z]{2,}/\S*", str(description_insta).strip())

                pod_list_ins = []
                dis_url_l = []
                for dum in des_url_match:
                    dis_url_l.append(dum)

                for dli in des_link_insta:
                    if dli:
                        dli_url = dli.get_attribute('href')
                        dis_url_l.append(dli_url)

                for url in list(set(dis_url_l))[:3]:
                    postdata["url"] = url
                    time.sleep(3)
                    if not url.__contains__("https") or not url.__contains__("http"):
                        url = "https://" + url
                    logger.info(f"Navigating to shopify url: {url}")

                    driver.get(url)
                    final_url = driver.current_url

                    # print("Final URL:", final_url)
                    logger.info(f"landingUrl: {final_url}")
                    time.sleep(5)
                    # driver.get(final_url)
                    postdata["landingUrl"] = final_url
                    logger.info(f"landing url: {driver.current_url}")
                    landing_screenshot = get_screenshot(driver, screenshot_directory)
                    postdata["screenshotPath"] = landing_screenshot
                    shop_params = ["irgwc=1"]
                    shop_domains = ["shopify."]
                    ebay_params = ["mkcid=1", "mkevt=1"]
                    ebay_domains = ['ebay.ph', 'ebay.co.uk', 'ebay.de', 'ebay.com.au', 'ebay.com', 'ebay.nl', 'ebay.ca',
                                    'ebay.fr', 'ebay.co.jp', 'ebay.pl', 'ebay.vn', 'tw.ebay.com', 'ebay.com.hk',
                                    'ebay.com.my',
                                    'ebay.com.sg', 'ebay.ch', 'ebay.co.th', 'ebay.it', 'ebay.ie', 'ebay.be',
                                    'gmarket.co.kr',
                                    'ebay.com.mx', 'ebay.se', 'ebay.es', 'ebay.at']
                    if any(sd in final_url for sd in shop_domains) and any(p in final_url for p in shop_params):
                        """any(sd in final_url for sd in shop_domains)"""
                        postdata["brand"] = "shopify"
                        foundingFlag = 1
                        driver.close()
                    if any(ed in final_url for ed in ebay_domains) and any(p in final_url for p in ebay_params):
                        """any(ed in final_url for ed in ebay_domains)"""
                        postdata["brand"] = "ebay"
                        foundingFlag = 1
                        driver.close()
                    pod_list_ins.append(postdata.copy())
                    if foundingFlag == 1:
                        break
                    logger.info(f"postdata: {postdata}")
                insta_data["description"] = description_insta
                time.sleep(6)
                print(f"pod_list_ins: {pod_list_ins}")
                insta_data["voilation"] = pod_list_ins
                if foundingFlag == 1:
                    break

            except TimeoutException as e:
                logger.info('time outs')
                # driver = webdriver.Chrome(service=Service(chrome_driver_path), options=options)
                insta_data['errorMessage'] = 'Time Out'
                insta_data['errorStatus'] = 1
                insta_data['errorStack'] = str(e)
                # rettuinsta_data)
                try:
                    driver.quit()
                except Exception as e:
                    # print(f'{e}')
                    logger.info(f'{e}')

                time.sleep(5)
            except SessionNotCreatedException as e:
                logger.info(f'SessionNotCreatedException: {e}')
                # driver = webdriver.Chrome(service=Service(chrome_driver_path), options=options)
                insta_data['errorMessage'] = 'Session Not Created'
                insta_data['errorStatus'] = 1
                insta_data['errorStack'] = str(e)
                # finalBody.append(insta_data)
                try:
                    driver.quit()
                except Exception as e:
                    # print(f'{e}')
                    logger.info(f'{e}')

                time.sleep(5)
                # continue
            except WebDriverException as e:
                logger.info(f"WebDriverException: {e}")
                # driver = webdriver.Chrome(service=Service(chrome_driver_path), options=options)
                insta_data['errorMessage'] = 'Web Driver Exception'
                insta_data['errorStatus'] = 1
                insta_data['errorStack'] = str(e)
                # finalBody.append(insta_data)
                try:
                    driver.quit()
                except Exception as e:
                    # print(f'{e}')
                    logger.info(f'{e}')

                time.sleep(5)
                # continue
            except ConnectionResetError as e:
                logger.info(f'ConnectionResetError: {e}')
                # driver = webdriver.Chrome(service=ServaD:\codeing_at_progress\Project_OLM\OLM_project_de\networklog\20241217150747fiddler_log.saz
                # ice(chrome_driver_path), options=options)
                insta_data['errorMessage'] = 'Connection Reset'
                insta_data['errorStatus'] = 1
                insta_data['errorStack'] = str(e)
                # finalBody.append(insta_data)
                try:
                    driver.quit()
                except Exception as e:
                    # print(f'{e}')
                    logger.info(f'{e}')

                time.sleep(5)
                # continue
            except urllib.error.URLError as e:
                logger.info(f'urllib.error.URLError: {e}')
                # driver = webdriver.Chrome(service=Service(chrome_driver_path), options=options)
                insta_data['errorMessage'] = 'urllib Error'
                insta_data['errorStatus'] = 1
                insta_data['errorStack'] = str(e)
                insta_data['AutomationEnd'] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                # finalBody.append(insta_data)
                try:
                    driver.quit()
                except Exception as e:
                    # print(f'{e}')
                    logger.info(f'{e}')

                time.sleep(5)
                # continue
            except KeyboardInterrupt:
                # Allow the user to interrupt the script with Ctrl+C
                pass
            finally:
                current_datetime1 = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                insta_data['AutomationEnd'] = current_datetime1
                insta_data_list.append(insta_data.copy())

    if foundingFlag == 0:
        pod_list_ins.clear()
        insta_data_list.clear()
        insta_data["logic"] = ""
        insta_data["AutomationStart"] = current_datetime_main
        insta_data["subcategory"] = ""
        insta_data["integrationUrl"] = ""
        insta_data["description"] = ""
        insta_data["voilation"] = []
        insta_data["screenshotPath"] = ""
        insta_data["errorStatus"] = 0
        insta_data["errorMessage"] = ""
        insta_data["errorStack"] = ""
        insta_data["AutomationEnd"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        insta_data_list.append(insta_data.copy())
    logger.info(f"insta_data_list: {insta_data_list}")
    try:
        if 'driver' in locals():
            driver.quit()
    except Exception as e:
        # print(f'{e}')
        logger.info(f'{e}')
    return insta_data_list
    # time.sleep(300)


def tiktok_scraper(data, ip):
    prefs = {"profile.default_content_setting_values.notifications": 2}
    edge_options = Options()
    edge_options.use_chromium = True
    edge_options.add_experimental_option("prefs", prefs)
    edge_options.add_argument("--log-level=0")
    edge_options.add_argument("--disable-features=PermissionsPolicyFeatures")
    edge_options.add_argument("--disable-blink-features=AutomationControlled")
    edge_options.add_argument('--enable-chrome-browser-cloud-management')
    edge_options.add_argument('--ignore-certificate-errors')
    edge_options.add_argument("--disable-restore-session-state")
    edge_options.add_argument("--disable-popup-blocking")
    edge_options.add_argument("--disable-notifications")
    edge_options.add_experimental_option("useAutomationExtension", False)
    edge_options.add_experimental_option("excludeSwitches", ["enable-automation"])
    edge_options.add_argument("--disable-gpu")
    edge_options.add_argument("accept-language=en-US,en;q=0.9")
    edge_options.add_argument("accept-encoding=gzip, deflate, br")
    edge_options.add_argument(f"user-data-dir={user_profile}")

    insta_data = {
        'taskId': data.get("taskId"),
        'projectId': data.get("projectId"),
        "language": ip.get("language"),
        "AutomationStart": "",
        'category': data.get("category"),
        "subcategory": ip.get("subcategory"),
        'domain': ip.get("url"),
        'logic': "",
        "integrationUrl": "",
        "description": "",
        "voilation": [],
        "screenshotPath": "",
        "errorStatus": 0,
        "errorMessage": "",
        "errorStack": "",
        "AutomationEnd": "",
    }
    current_datetime_main = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    inta_data_list = []
    driver = None
    foundingFlag = 0
    try:
        driver = webdriver.Chrome(service=Service(chrome_driver_path), options=edge_options)
        driver.maximize_window()
        insta_data["AutomationStart"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        mainUrl = ip.get("url")
        driver.get(mainUrl)
        driver.set_page_load_timeout(120)
        time.sleep(9)
        # time.sleep(900)

        try:
            js_query1 = """document.querySelector("button[class='TUXButton TUXButton--default TUXButton--medium TUXButton--secondary']").click();"""
            driver.execute_script(js_query1)
            time.sleep(3)
            js_query2 = """document.querySelector('div[data-e2e="modal-close-inner-button"]').click();"""
            driver.execute_script(js_query2)
        except Exception:
            print("Popup close not found")

        try:
            bio_des_raw = driver.find_element(By.CSS_SELECTOR, 'h2[data-e2e="user-bio"]')
            bio_des = bio_des_raw.text
        except Exception as ie:
            bio_des = ""

        print(f"description: {bio_des}")
        insta_data["description"] = bio_des
        try:
            screenshot_dec = get_screenshot(driver, screenshot_directory)
            insta_data["screenshotPath"] = screenshot_dec
        except Exception:
            insta_data["screenshotPath"] = ""
            print("Screenshot failed")
        try:
            links_da = driver.find_elements(By.CSS_SELECTOR, 'a[data-e2e="user-link"]')
            links = list(map(lambda post: post.get_attribute('href'), links_da))
        except Exception:
            links = []
        try:
            bio_des_raw = driver.find_element(By.CSS_SELECTOR, 'h2[data-e2e="user-bio"]')
            bio_des = bio_des_raw.text
            des_url_match = re.findall(r"(?:https?://|http://)?(?:[\w-]+\.)+[a-z]{2,}(?:/\S+)?", str(bio_des).strip())
        except:
            des_url_match = []
        links = des_url_match + links
        # links = list(set(links))
        logger.info(f"links_datakjsadlksafsajk: {links}")
        pod_list = []
        for link in links:
            insta_data["logic"] = "TT_Bio"
            # logger.info(f"post_url: {link}")
            insta_data["integrationUrl"] = mainUrl
            postdata = {"url": "", "landingUrl": "", "screenshotPath": "", "brand": ""}

            if not link.__contains__("https") or not link.__contains__("http"):
                link = "https://" + link
            logger.info(f"Navigating to shopify url: {link}")
            postdata["url"] = link
            time.sleep(3)
            try:
                try:
                    driver.get(link)
                    final_url = driver.current_url
                except Exception as e:
                    try:
                        from playwright.sync_api import sync_playwright
                        with sync_playwright() as p:
                            browser = p.chromium.launch(headless=True)
                            page = browser.new_page()
                            page.goto(link, timeout=20000)
                            final_url = page.url
                    except:
                        pass
                        # print("Final URL:", final_url)
                logger.info(f"Final URL: {final_url}")
                time.sleep(5)
                # driver.get(final_url)
                postdata["landingUrl"] = final_url
                logger.info(f"landing url: {driver.current_url}")
                time.sleep(5)
                landing_screenshot = get_screenshot(driver, screenshot_directory)
                postdata["screenshotPath"] = landing_screenshot
                shop_params = ["irgwc=1"]
                shop_domains = ["shopify."]
                ebay_params = ["mkcid=1", "mkevt=1"]
                ebay_domains = ['ebay.ph', 'ebay.co.uk', 'ebay.de', 'ebay.com.au', 'ebay.com', 'ebay.nl', 'ebay.ca',
                                'ebay.fr', 'ebay.co.jp', 'ebay.pl', 'ebay.vn', 'tw.ebay.com', 'ebay.com.hk', 'ebay.com.my',
                                'ebay.com.sg', 'ebay.ch', 'ebay.co.th', 'ebay.it', 'ebay.ie', 'ebay.be', 'gmarket.co.kr',
                                'ebay.com.mx', 'ebay.se', 'ebay.es', 'ebay.at']
                if any(sd in final_url for sd in shop_domains) and any(p in final_url for p in shop_params):
                    """any(sd in final_url for sd in shop_domains)"""
                    postdata["brand"] = "shopify"
                    foundingFlag = 1
                    driver.close()
                if any(ed in final_url for ed in ebay_domains) and any(p in final_url for p in ebay_params):
                    """any(ed in final_url for ed in ebay_domains)"""
                    postdata["brand"] = "ebay"
                    foundingFlag = 1
                    driver.close()
                pod_list.append(postdata.copy())
                if foundingFlag == 1:
                    break
            except Exception as t1e:
                pass
        insta_data["voilation"] = pod_list
        insta_data["AutomationEnd"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        inta_data_list.append(insta_data.copy())
        print(f"inta_data_list: {inta_data_list}")

        if foundingFlag == 0:
            insta_data["AutomationStart"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            insta_data["logic"] = "TT_Reels"
            inta_data_list.clear()
            pod_list.clear()
            driver.get(mainUrl)
            time.sleep(3)
            try:
                js_query1 = """document.querySelector("button[class='TUXButton TUXButton--default TUXButton--medium TUXButton--secondary']").click();"""
                driver.execute_script(js_query1)
                time.sleep(3)
                js_query2 = """document.querySelector('div[data-e2e="modal-close-inner-button"]').click();"""
                driver.execute_script(js_query2)
            except Exception:
                print("Popup close not found")
            try:
                post_tag = WebDriverWait(driver, 21).until(
                    EC.presence_of_all_elements_located(
                        (By.CSS_SELECTOR, 'a[class="css-143ggr2-5e6d46e3--AVideoContainer eihah114"]'))
                )
                print(f"Total posts found: {len(post_tag)}")
                post_urls = [post.get_attribute('href') for post in post_tag]
            except Exception as e:
                post_urls = []

            for post_url in post_urls[:3]:
                logger.info(f"post_url: {post_url}")
                insta_data["integrationUrl"] = post_url
                postdata = {"url": "", "landingUrl": "", "screenshotPath": "", "brand": ""}

                driver.get(post_url)
                time.sleep(9)

                try:
                    js_query1 = """document.querySelector("button[class='TUXButton TUXButton--default TUXButton--medium TUXButton--secondary']").click();"""
                    driver.execute_script(js_query1)
                    time.sleep(3)
                    js_query2 = """document.querySelector('div[data-e2e="modal-close-inner-button"]').click();"""
                    driver.execute_script(js_query2)
                    time.sleep(3)
                except Exception as e:
                    logger.info("got error here")
                try:
                    time.sleep(3)
                    js_query = """document.querySelector('video[crossorigin="use-credentials"]').click();"""
                    driver.execute_script(js_query)
                    print("video stops successfully.")
                except Exception:
                    print("Error stopping video")

                try:
                    time.sleep(5)
                    description_tik = driver.find_element(By.CSS_SELECTOR, 'div[data-e2e="browse-video-desc"]').text
                except Exception:
                    description_tik = ""

                insta_data["description"] = description_tik
                print(f"description: {description_tik}")
                des_links = driver.find_elements(
                    By.CSS_SELECTOR,
                    'a[class="css-1rd856r-5e6d46e3--StyledCommonLink e24owzw6 link-a11y-focus"]'
                )
                try:
                    des_url_match = re.findall(r"(?:https?://)?[\w.-]+\.[a-z]{2,}/\S*", str(description_tik).strip())
                except Exception as e:
                    des_url_match = ""

                pod_list = []

                description_url_list = []
                for des_url_dum in des_url_match:
                    description_url_list.append(des_url_dum)

                for d_l in des_links:
                    hash_tag_url = d_l.get_attribute('href') if d_l else ""
                    description_url_list.append(hash_tag_url)

                try:
                    screenshot_dec = get_screenshot(driver, screenshot_directory)
                    insta_data["screenshotPath"] = screenshot_dec
                except Exception:
                    insta_data["screenshotPath"] = ""
                    print("Screenshot failed")

                for url in set(description_url_list):
                    postdata["url"] = url
                    time.sleep(3)
                    if not url.__contains__("https") or not url.__contains__("http"):
                        url = "https://" + url
                    logger.info(f"Navigating to shopify url: {url}")
                    try:
                        driver.get(link)
                        final_url = driver.current_url
                    except Exception as e:
                        from playwright.sync_api import sync_playwright
                        with sync_playwright() as p:
                            browser = p.chromium.launch(headless=True)
                            page = browser.new_page()
                            page.goto(link, timeout=20000)
                            final_url = page.url
                            # print("Final URL:", final_url)
                    logger.info(f"Final URL: {final_url}")
                    time.sleep(5)
                    # driver.get(final_url)
                    postdata["landingUrl"] = final_url
                    logger.info(f"landing url: {driver.current_url}")
                    time.sleep(5)
                    landing_screenshot = get_screenshot(driver, screenshot_directory)
                    postdata["screenshotPath"] = landing_screenshot
                    shop_params = ["irgwc=1"]
                    shop_domains = ["shopify."]
                    ebay_params = ["mkcid=1", "mkevt=1"]
                    ebay_domains = ['ebay.ph', 'ebay.co.uk', 'ebay.de', 'ebay.com.au', 'ebay.com', 'ebay.nl', 'ebay.ca',
                                    'ebay.fr', 'ebay.co.jp', 'ebay.pl', 'ebay.vn', 'tw.ebay.com', 'ebay.com.hk',
                                    'ebay.com.my',
                                    'ebay.com.sg', 'ebay.ch', 'ebay.co.th', 'ebay.it', 'ebay.ie', 'ebay.be',
                                    'gmarket.co.kr',
                                    'ebay.com.mx', 'ebay.se', 'ebay.es', 'ebay.at']
                    if any(sd in final_url for sd in shop_domains) and any(p in final_url for p in shop_params):
                        """any(sd in final_url for sd in shop_domains)"""
                        postdata["brand"] = "shopify"
                        foundingFlag = 1
                        driver.close()
                    if any(ed in final_url for ed in ebay_domains) and any(p in final_url for p in ebay_params):
                        """any(ed in final_url for ed in ebay_domains)"""
                        postdata["brand"] = "ebay"
                        foundingFlag = 1
                        driver.close()
                    pod_list.append(postdata.copy())
                    if foundingFlag == 1:
                        break
                insta_data["voilation"] = pod_list
                insta_data["AutomationEnd"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

                inta_data_list.append(insta_data.copy())
                print(f"inta_data_list: {inta_data_list}")

        if foundingFlag == 0:
            inta_data_list.clear()
            pod_list.clear()
            insta_data["logic"] = ""
            insta_data["AutomationStart"] = current_datetime_main
            insta_data["subcategory"] = ""
            insta_data["integrationUrl"] = ""
            insta_data["description"] = ""
            insta_data["voilation"] = []
            insta_data["screenshotPath"] = ""
            insta_data["errorStatus"] = 0
            insta_data["errorMessage"] = ""
            insta_data["errorStack"] = ""
            insta_data["AutomationEnd"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            inta_data_list.append(insta_data.copy())
            print(f"inta_data_list: {inta_data_list}")

    except TimeoutException as e:
        insta_data['errorMessage'] = 'Time out'
        insta_data['errorStatus'] = 1
        insta_data['errorStack'] = str(e)
        insta_data['AutomationEnd'] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        inta_data_list.append(insta_data.copy())
    except SessionNotCreatedException as e:
        insta_data['errorMessage'] = 'session not created'
        insta_data['errorStatus'] = 1
        insta_data['errorStack'] = str(e)
        insta_data['AutomationEnd'] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        inta_data_list.append(insta_data.copy())
    except WebDriverException as e:
        insta_data['errorMessage'] = 'web driver exception'
        insta_data['errorStatus'] = 1
        insta_data['errorStack'] = str(e)
        insta_data['AutomationEnd'] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        inta_data_list.append(insta_data.copy())
    except ConnectionResetError as e:
        insta_data['errorMessage'] = 'connection reset'
        insta_data['errorStatus'] = 1
        insta_data['errorStack'] = str(e)
        insta_data['AutomationEnd'] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        inta_data_list.append(insta_data.copy())
    except urllib.error.URLError as e:
        insta_data['errorMessage'] = 'url lib error'
        insta_data['errorStatus'] = 1
        insta_data['errorStack'] = str(e)
        insta_data['AutomationEnd'] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        inta_data_list.append(insta_data.copy())
    except Exception as e:
        insta_data["errorStatus"] = 1
        insta_data["errorMessage"] = "error"
        insta_data["errorStack"] = str(e)
        insta_data["AutomationEnd"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        inta_data_list.append(insta_data.copy())
    finally:
        if driver:
            driver.quit()

    return inta_data_list


def twitter_scraper(inputt, domain):
    prefs = {"profile.default_content_setting_values.notifications": 2}
    edge_options = Options()
    edge_options.use_chromium = True
    edge_options.add_experimental_option("prefs", prefs)
    # edge_options.add_argument(f"--load-extension={har_extension_path}")
    edge_options.add_argument("--log-level=0")
    edge_options.add_argument("--start-maximized")
    edge_options.add_argument(
        "user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
    edge_options.add_argument("--disable-features=PermissionsPolicyFeatures")
    edge_options.add_argument("--disable-blink-features=AutomationControlled")
    edge_options.add_argument('--enable-chrome-browser-cloud-management')
    edge_options.add_argument('--ignore-certificate-errors')
    edge_options.add_argument("--disable-restore-session-state")
    edge_options.add_argument("--disable-popup-blocking")
    edge_options.add_argument("--disable-notifications")
    edge_options.add_experimental_option("useAutomationExtension", False)
    edge_options.add_experimental_option("excludeSwitches", ["enable-automation"])
    edge_options.add_argument("--disable-gpu")
    edge_options.add_argument("accept-language=en-US,en;q=0.9")
    edge_options.add_argument("accept-encoding=gzip, deflate, br")
    edge_options.add_argument(f"user-data-dir={user_profile}")
    insta_data = {
        "taskId": inputt.get("taskId"),
        "projectId": inputt.get("projectId"),
        "domain": "",
        "language": "",
        "AutomationStart": "",
        "category": inputt.get('category'),
        "subcategory": "",
        "logic": "",
        "integrationUrl": "",
        "description": "",
        "voilation": [],
        "screenshotPath": "",
        "errorStatus": 0,
        "errorMessage": "",
        "errorStack": "",
        "AutomationEnd": ""
    }
    # domains = domain.get('domain')
    current_datetime_main = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    insta_data_list = []
    # for domain in domains:

    mainUrl = domain.get('url')
    insta_data["domain"] = f"{mainUrl}"
    insta_data["subcategory"] = domain.get('subcategory')
    insta_data["language"] = domain.get('language')
    driver = webdriver.Chrome(service=Service(chrome_driver_path), options=edge_options)
    driver.maximize_window()
    # time.sleep(3000)
    driver.get(mainUrl)

    if not os.path.exists(cookie_file):
        input("👉 Log in manually, then press Enter here once you’re on your home feed...")
        with open(cookie_file, "w") as f:
            json.dump(driver.get_cookies(), f)
    else:
        with open(cookie_file, "r") as f:
            cookies = json.load(f)
        driver.get("https://x.com")
        for c in cookies:
            c.pop('sameSite', None)
            try:
                driver.add_cookie(c)
            except Exception:
                pass
    time.sleep(3000)
    foundingFlag = 0


def discord_scraper(inputt, domain):
    prefs = {"profile.default_content_setting_values.notifications": 2}
    edge_options = Options()
    edge_options.use_chromium = True
    edge_options.add_experimental_option("prefs", prefs)
    # edge_options.add_argument(f"--load-extension={har_extension_path}")
    edge_options.add_argument("--log-level=0")
    edge_options.add_argument("--disable-features=PermissionsPolicyFeatures")
    edge_options.add_argument("--disable-blink-features=AutomationControlled")
    edge_options.add_argument('--enable-chrome-browser-cloud-management')
    edge_options.add_argument('--ignore-certificate-errors')
    edge_options.add_argument("--disable-restore-session-state")
    edge_options.add_argument("--disable-popup-blocking")
    edge_options.add_argument("--disable-notifications")
    edge_options.add_experimental_option("useAutomationExtension", False)
    edge_options.add_experimental_option("excludeSwitches", ["enable-automation"])
    edge_options.add_argument("--disable-gpu")
    edge_options.add_argument("accept-language=en-US,en;q=0.9")
    edge_options.add_argument("accept-encoding=gzip, deflate, br")
    edge_options.add_argument(f"user-data-dir={user_profile}")
    insta_data = {
        "taskId": inputt.get("taskId"),
        "projectId": inputt.get("projectId"),
        "domain": "",
        "language": "",
        "AutomationStart": "",
        "category": inputt.get('category'),
        "subcategory": "",
        "logic": "",
        "integrationUrl": "",
        "description": "",
        "voilation": [],
        "screenshotPath": "",
        "errorStatus": 0,
        "errorMessage": "",
        "errorStack": "",
        "AutomationEnd": ""
    }
    # domains = domain.get('domain')
    current_datetime_main = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    insta_data_list = []
    # for domain in domains:

    mainUrl = domain.get('url')
    insta_data["domain"] = f"{mainUrl}"
    insta_data["subcategory"] = domain.get('subcategory')
    insta_data["language"] = domain.get('language')
    driver = webdriver.Chrome(service=Service(chrome_driver_path), options=edge_options)
    driver.maximize_window()
    driver.get(mainUrl)
    time.sleep(15)
    # time.sleep(3000)
    foundingFlag = 0

    data_raw = driver.find_elements(By.CSS_SELECTOR, 'div[id*="message-content"]')
    screenshot_sec = get_screenshot(driver, screenshot_directory)
    insta_data["screenshotPath"] = screenshot_sec
    for d_r in data_raw:
        try:
            try:
                link = d_r.find_element(By.CSS_SELECTOR, 'div[id*="message-content"] a').get_attribute('href')
            except WebDriverException as WE:
                link = ''
            print(f"link: {link}")
            des = d_r.text
            if 'shopify.' in link or 'ebay.' in link:
                insta_data["logic"] = "Discord_Message"
                insta_data["description"] = des
                insta_data["integrationUrl"] = mainUrl
                postdata = {"url": link, "landingUrl": "", "screenshotPath": "", "brand": ""}
                time.sleep(3)
                if not link.__contains__("https") or not link.__contains__("http"):
                    link = "https://" + link
                logger.info(f"Navigating to shopify url: {link}")
                try:
                    driver.get(link)
                    final_url = driver.current_url
                except Exception as e:
                    from playwright.sync_api import sync_playwright
                    with sync_playwright() as p:
                        browser = p.chromium.launch(headless=True)
                        page = browser.new_page()
                        page.goto(link, timeout=20000)
                        final_url = page.url
                        # print("Final URL:", final_url)
                logger.info(f"Final URL: {final_url}")
                time.sleep(5)
                # driver.get(final_url)
                postdata["landingUrl"] = final_url
                logger.info(f"landing url: {driver.current_url}")
                time.sleep(5)
                landing_screenshot = get_screenshot(driver, screenshot_directory)
                postdata["screenshotPath"] = landing_screenshot
                shop_params = ["irgwc=1"]
                shop_domains = ["shopify."]
                ebay_params = ["mkcid=1", "mkevt=1"]
                ebay_domains = ['ebay.ph', 'ebay.co.uk', 'ebay.de', 'ebay.com.au', 'ebay.com', 'ebay.nl', 'ebay.ca',
                                'ebay.fr', 'ebay.co.jp', 'ebay.pl', 'ebay.vn', 'tw.ebay.com', 'ebay.com.hk',
                                'ebay.com.my',
                                'ebay.com.sg', 'ebay.ch', 'ebay.co.th', 'ebay.it', 'ebay.ie', 'ebay.be',
                                'gmarket.co.kr',
                                'ebay.com.mx', 'ebay.se', 'ebay.es', 'ebay.at']
                if any(sd in final_url for sd in shop_domains) and any(p in final_url for p in shop_params):
                    """any(sd in final_url for sd in shop_domains)"""
                    postdata["brand"] = "shopify"
                    foundingFlag = 1
                    driver.close()
                if any(ed in final_url for ed in ebay_domains) and any(p in final_url for p in ebay_params):
                    """any(ed in final_url for ed in ebay_domains)"""
                    postdata["brand"] = "ebay"
                    foundingFlag = 1
                    driver.close()
                insta_data["voilation"].append(postdata.copy())
                logger.info(f"postdata: {postdata}")
                if foundingFlag == 1:
                    break
        except TimeoutException as e:
            logger.info('time outs')
            # driver = webdriver.Chrome(service=Service(chrome_driver_path), options=options)
            insta_data['errorMessage'] = 'Time Out'
            insta_data['errorStatus'] = 1
            insta_data['errorStack'] = str(e)
            # rettuinsta_data)
            try:
                driver.quit()
            except Exception as e:
                # print(f'{e}')
                logger.info(f'{e}')

            time.sleep(5)
        except SessionNotCreatedException as e:
            logger.info(f'SessionNotCreatedException: {e}')
            # driver = webdriver.Chrome(service=Service(chrome_driver_path), options=options)
            insta_data['errorMessage'] = 'Session Not Created'
            insta_data['errorStatus'] = 1
            insta_data['errorStack'] = str(e)
            # finalBody.append(insta_data)
            try:
                driver.quit()
            except Exception as e:
                # print(f'{e}')
                logger.info(f'{e}')

            time.sleep(5)
            # continue
        except WebDriverException as e:
            logger.info(f"WebDriverException: {e}")
            # driver = webdriver.Chrome(service=Service(chrome_driver_path), options=options)
            insta_data['errorMessage'] = 'Web Driver Exception'
            insta_data['errorStatus'] = 1
            insta_data['errorStack'] = str(e)
            # finalBody.append(insta_data)
            try:
                driver.quit()
            except Exception as e:
                # print(f'{e}')
                logger.info(f'{e}')

            time.sleep(5)
            # continue
        except ConnectionResetError as e:
            logger.info(f'ConnectionResetError: {e}')
            # driver = webdriver.Chrome(service=ServaD:\codeing_at_progress\Project_OLM\OLM_project_de\networklog\20241217150747fiddler_log.saz
            # ice(chrome_driver_path), options=options)
            insta_data['errorMessage'] = 'Connection Reset'
            insta_data['errorStatus'] = 1
            insta_data['errorStack'] = str(e)
            # finalBody.append(insta_data)
            try:
                driver.quit()
            except Exception as e:
                # print(f'{e}')
                logger.info(f'{e}')

            time.sleep(5)
            # continue
        except urllib.error.URLError as e:
            logger.info(f'urllib.error.URLError: {e}')
            # driver = webdriver.Chrome(service=Service(chrome_driver_path), options=options)
            insta_data['errorMessage'] = 'urllib Error'
            insta_data['errorStatus'] = 1
            insta_data['errorStack'] = str(e)
            insta_data['AutomationEnd'] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            # finalBody.append(insta_data)
            try:
                driver.quit()
            except Exception as e:
                # print(f'{e}')
                logger.info(f'{e}')

            time.sleep(5)
            # continue
        except KeyboardInterrupt:
            # Allow the user to interrupt the script with Ctrl+C
            pass
        finally:
            current_datetime1 = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            insta_data['AutomationEnd'] = current_datetime1
            insta_data_list.append(insta_data.copy())
    return insta_data


def main():
    conf_path = r"D:\codeing_at_progress\PythonBasics\U_S\data_scraper_for_AI\conf\conf1.json"
    with open(conf_path, 'r', encoding='utf-8') as f:
        inputt = json.load(f)

    keyword = inputt.get("domain")
    finalBody = []
    for domain in keyword:
        print(f"domain: {domain}")
        # typee = inputt.get('type')
        if domain.get("subcategory") == 'instagram' and inputt.get("category") == 'social_media':
            data_body = instagram_scraper(inputt, domain)
            logger.info(f"data_body: {data_body}")
            finalBody.append(data_body)
        if domain.get("subcategory") == 'tiktok' and inputt.get("category") == 'social_media':
            data_body = tiktok_scraper(inputt, domain)
            logger.info(data_body)
            finalBody.append(data_body)
        if domain.get("subcategory") == 'twitter' and inputt.get("category") == 'social_media':
            data_body = twitter_scraper(inputt, domain)
            logger.info(data_body)
            finalBody.append(data_body)
        if domain.get("subcategory") == 'discord' and inputt.get("category") == 'social_media':
            data_body = discord_scraper(inputt, domain)
            logger.info(data_body)
            finalBody.append(data_body)

    # if len(finalBody) == 1:
    #     final_finalBody = finalBody[0]
    #     with open(rf"{depthoutput}\depth1_ss.json", "w") as outfile:
    #         json.dump(final_finalBody, outfile, indent=4)
    # else:
    #     final_finalBody = [d for sublist in finalBody for d in sublist if isinstance(d, dict)]
    #     with open(rf"{depthoutput}\depth1_ss.json", "w") as outfile:
    #         json.dump(final_finalBody, outfile, indent=4)

    merged_data = []

    for item in finalBody:
        if isinstance(item, list):
            merged_data.extend(item)
        elif isinstance(item, dict):
            merged_data.append(item)
        else:
            logger.warning(f"Unexpected type in finalBody: {type(item)}")

    # --- OUTPUT ---
    os.makedirs(depthoutput, exist_ok=True)
    output_path = os.path.join(depthoutput, "depth1_ss.json")

    with open(output_path, "w", encoding="utf-8") as outfile:
        json.dump(merged_data, outfile, indent=4, ensure_ascii=False)

    print(f"✅ Saved {len(merged_data)} records to {output_path}")

if __name__ == '__main__':
    # insta_url = "https://instagram.com/adrianmorrison"
    # instagram_scraper(insta_url)
    # insta_url = "https://www.tiktok.com/@charlidamelio"
    # tiktok_scraper(insta_url)
    main()
