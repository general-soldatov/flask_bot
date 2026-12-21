import json
import time
import aioboto3
from .functool import Scores
# from boto_orm.s3_manager import AWSConfig, AWSSession

from app.config.config import s3_config, session, AWSConfig, AWSSession
from app.ydb_connect import ManageVK, Students

SCORES = "https://storage.yandexcloud.net/termex-bot/scores.json"

class S3Manager:
    def __init__(self, bucket_name: str, s3_config: AWSConfig, session: AWSSession):
        self.config = dict(service_name = s3_config.service_name,
            endpoint_url=s3_config.endpoint_url,
            aws_access_key_id=session.access_key,
            aws_secret_access_key=session.secret_key)
        self.bucket_name = bucket_name

    async def get_str_object(self, path):
        session = aioboto3.Session()
        async with session.client(**self.config) as s3:
            response = await s3.get_object(Bucket=self.bucket_name, Key=path)
            # Чтение тела ответа тоже асинхронное
            data = await response["Body"].read()
            return data

    async def put_object(self, body, name_file):
        session = aioboto3.Session()
        async with session.client(**self.config) as s3:
            await s3.put_object(
                Bucket=self.bucket_name,
                Key=name_file,
                Body=body
            )

async def get_rate(profile: str, bucket_name: str):
    s3 = S3Manager(bucket_name, s3_config, session)
    data = await s3.get_str_object(f'rate/{profile}.json')
    return json.loads(data)[:10]


async def maker(users: list, subject: str, stepik: list):
    start = time.time()
    study_list = []
    profile_list = []
    message = []
    s3 = S3Manager(f'{subject}-bot', s3_config, session)
    scores = await Scores.model_construct(SCORES)
    try:
        for item in users:
            step = None
            for elem in stepik:
                if elem.id == item.id:
                    step = elem
                    break

            study = {
                "name": item.full_name,
                "profile": item.profile,
                "score": scores.get_mark(item, step)["rate"]
            }
            study_list.append(study)

            if item.profile not in profile_list:
                profile_list.append(item.profile)

        for profile in profile_list:
            lst = filter(lambda x: x['profile'] == profile, study_list)
            data_json = []
            for i, item in enumerate(sorted(lst, key=lambda x: x['score'], reverse=True), 1):
                item['rate'] = i
                data_json.append(item)
            data = json.dumps(data_json, ensure_ascii=False, indent=4)
            await s3.put_object(body=data, name_file=f'rate/{profile}.json')
            message.append(f'File {profile}.json is created!')

    except Exception as e:
        finish = time.time()
        return {
        'message': e,
        'time': str(finish - start)
        }
    finish = time.time()
    return {
        'message': '\n'.join(message),
        'time': str(finish - start)
        }

async def rate_score_vk():
    data = None
    buckets = ['phys', 'termex']
    text = []
    db = ManageVK()
    for subject in buckets:
        data = await db.select_keys(Students, subject=subject)
        step = await db.get_all_stepik()
        if not data:
            continue
        elem = await maker(data, subject, step)
        text.append(elem)

    return text