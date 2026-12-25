#import <Foundation/Foundation.h>

#ifndef SCREENSHOT_OCR_ROOT
#define SCREENSHOT_OCR_ROOT ""
#endif

// 启动仓库中的 Python venv。让 macOS 的 TCC 权限归属于原生 app 包，
// 而不是 shell 解释器（否则会提示授权给 bash）。
int main(int argc, const char *argv[]) {
    @autoreleasepool {
        NSProcessInfo *info = [NSProcessInfo processInfo];
        NSString *root = [info.environment objectForKey:@"SCREENSHOT_OCR_ROOT"];
        if (root.length == 0) {
            NSString *baked = [NSString stringWithUTF8String:SCREENSHOT_OCR_ROOT];
            if (baked.length > 0) {
                root = baked;
            }
        }
        if (root.length == 0) {
            root = [[info.environment objectForKey:@"HOME"]
                    stringByAppendingPathComponent:@"screenshot-ocr"];
        }

        NSString *python = [root stringByAppendingPathComponent:@".venv/bin/python"];
        NSString *script = [root stringByAppendingPathComponent:@"screen_shot.py"];
        NSFileManager *fm = [NSFileManager defaultManager];
        if (![fm isExecutableFileAtPath:python] || ![fm fileExistsAtPath:script]) {
            NSLog(@"ScreenshotOCR: python or script missing under %@", root);
            return 1;
        }

        NSTask *task = [[NSTask alloc] init];
        task.launchPath = python;
        task.arguments = @[script];
        task.currentDirectoryPath = root;
        @try {
            [task launch];
        } @catch (NSException *e) {
            NSLog(@"ScreenshotOCR: failed to launch python: %@", e);
            return 1;
        }
        [task waitUntilExit];
        return task.terminationStatus;
    }
}
